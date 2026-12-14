import CryptoKit
import Foundation
import UIKit

/// Junta tudo que o aparelho consegue medir sem decidir nada.
/// Toda comparação (hash oficial, allowlist, bloco de apps) acontece no servidor.
enum Coletor {
    @MainActor
    static func executar() async -> Coleta {
        var probes: [Probe] = []

        let integridade = await Task.detached(priority: .userInitiated) {
            CodeIntegrity.inspecionar()
        }.value
        var fatos = integridade.fatos
        probes += integridade.probes

        let jb = await Task.detached(priority: .userInitiated) {
            Jailbreak.medir()
        }.value
        probes += jb
        probes.append(Jailbreak.medirEsquemas())

        // Integridade do próprio processo: pega tweak injetado em nós.
        let proprio = await Task.detached(priority: .userInitiated) {
            OwnIntegrity.medir()
        }.value
        if proprio.textoGravavel {
            probes.append(Probe(
                id: "texto_gravavel", family: "B", state: .suspeito,
                detail: "__TEXT do nosso binário está gravável em memória"
            ))
        }
        if !proprio.regioesRWX.isEmpty {
            probes.append(Probe(
                id: "texto_rwx", family: "B", state: .suspeito,
                detail: "\(proprio.regioesRWX.count) regiões RWX: "
                    + proprio.regioesRWX.prefix(4).joined(separator: ", ")
            ))
        }
        if !proprio.imagensFora.isEmpty {
            probes.append(Probe(
                id: "imagem_fora_sistema", family: "B", state: .suspeito,
                detail: proprio.imagensFora.prefix(6).joined(separator: ", ")
            ))
        }
        // Se o dyld do PRÓPRIO anticheat tem tweak, todo probe acima é falsificável.
        if !proprio.injetadasProprias.isEmpty {
            probes.append(Probe(
                id: "app_hookado", family: "B", state: .suspeito,
                detail: "dyld do anticheat com " + proprio.injetadasProprias.prefix(3).joined(separator: ", ")
            ))
        }
        if OwnIntegrity.proprioAlterado() {
            probes.append(Probe(id: "proprio_alterado", family: "B",
                                state: .suspeito,
                                detail: "__TEXT do guard diverge do disco"))
        }
        fatos.imagens = Array(proprio.imagens.prefix(300))
        if let exe = Bundle.main.executableURL,
           let laudoProprio = try? MachOAlvo.inspecionar(exe) {
            fatos.guardCdhash = laudoProprio.cdhashSHA1
        }

        probes += Ambiente.ui(into: &fatos)
        probes += Ambiente.hardware(into: &fatos)
        let (perifericos, devmodeIncerto) = Perifericos.medir()
        probes += perifericos
        fatos.devmodeIncerto = devmodeIncerto

        let bundleFF = fatos.binario.map { URL(fileURLWithPath: $0).deletingLastPathComponent() }
        probes += Higiene.medir(bundleFreeFire: bundleFF, versao: fatos.versao)
        let introspecao = Introspecao.medir(cdhashDisco: fatos.cdhash)
        probes += introspecao.probes
        if introspecao.pid > 0 && AppLookup.freeFire() == nil {
            probes.append(Probe(id: "container_alternativo", family: "A",
                                state: .suspeito,
                                detail: "processo do FF vivo sem bundle instalado (LiveContainer?)"))
        }
        fatos.capacidadeMemoria = introspecao.capacidade
        fatos.origemGuard = Introspecao.origemGuard()
        probes += UnityIntegrity.medir(bundle: bundleFF)
        probes += RecursosIntegrity.medir(bundle: bundleFF)
        probes += VMCheck.medir()
        probes += DevModeCheck.medir()
        probes += CheatApps.medir()
        let perfil = PerfilGuard.medir()
        probes += perfil.probes
        fatos.perfilExpiraEm = perfil.expiraEm
        fatos.bootMin = Higiene.bootUptimeMin() ?? 0
        fatos.bundleMin = bundleFF.flatMap { Higiene.idadeMinutos(de: $0) }
        fatos.acMin = Higiene.idadeMinutos(de: Bundle.main.bundleURL)
        fatos.eventosTela = Perifericos.eventosRecentes()
        fatos.ios = UIDevice.current.systemVersion

        // Fingerprint de hardware: não sobrevive a wipe, mas sobrevive a reinstall
        // e a troca de device_id — é o que liga o aparelho ao grafo do servidor.
        let base = [fatos.ios, fatos.modelo, fatos.maquina, fatos.gpu,
                    String(fatos.memsMB), String(fatos.discoGB)].joined(separator: "|")
        fatos.fp = String(
            SHA256.hash(data: Data(base.utf8)).map { String(format: "%02x", $0) }.joined().prefix(32)
        )

        let apps = await Task.detached(priority: .utility) {
            AppLookup.instalados()
        }.value
        let inventario = Inventory.medir(apps)
        probes += inventario.probes
        fatos.apps = inventario.ids

        fatos.bindingOK = DeviceBinding.compartilhado.chavePrivada() != nil
        if !fatos.bindingOK {
            probes.append(Probe(
                id: "binding_ausente", family: "E", state: .indeterminado,
                detail: "Secure Enclave não criou a chave P-256"
            ))
        }

        if fatos.hashArquivo == nil {
            probes.append(Probe(
                id: "hash_indisponivel", family: "A", state: .indeterminado,
                detail: "sem bytes do binário — Camada A degradada"
            ))
        }

        return Coleta(probes: probes, fatos: fatos)
    }
}
