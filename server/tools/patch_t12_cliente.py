"""v6.21 — T12 no cliente: contador de abertura, envio e menu."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# EstadoPersistente: contador
p = RAIZ / "ios/GuardFF/Core/EstadoPersistente.swift"
t = p.read_text(encoding="utf-8")
if "contarAberturaT12" not in t:
    t = t.replace("    static func registrarGuard() -> Double {", '''    /// T12: quantas aberturas do app já foram medidas nesta instalação.
    static func contarAberturaT12() -> Int {
        let atual = Int(ler("t12_abertura") ?? "0") ?? 0
        let proximo = atual + 1
        _ = gravar(String(proximo), "t12_abertura")
        return proximo
    }

    static func registrarGuard() -> Double {''')
p.write_text(t, encoding="utf-8")

# APIClient: enviarT12
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "enviarT12" not in t:
    t = t.replace("    func enviarDiag(_ corpo: DiagReq, token: String) async throws {", '''    func enviarT12(deviceId: String, ios: String, maquina: String,
                   abertura: Int, linhas: String) async throws {
        let token = (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? ""
        guard !token.isEmpty else { return }
        var req = URLRequest(url: URL(string: base.absoluteString.replacingOccurrences(
            of: "/api", with: ""))!.appendingPathComponent("diag/t12"))
        req.httpMethod = "POST"
        req.timeoutInterval = 30
        req.setValue("application/json", forHTTPHeaderField: "content-type")
        req.setValue(token, forHTTPHeaderField: "x-diag-token")
        let corpo: [String: Any] = ["device_id": deviceId, "ios": ios,
                                    "maquina": maquina, "abertura": abertura,
                                    "linhas": linhas]
        req.httpBody = try JSONSerialization.data(withJSONObject: corpo)
        let (_, resposta) = try await sessao.data(for: req)
        guard let http = resposta as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
            throw APIErro.http((resposta as? HTTPURLResponse)?.statusCode ?? 0, "t12 recusado")
        }
    }

    func enviarDiag(_ corpo: DiagReq, token: String) async throws {''')
p.write_text(t, encoding="utf-8")

# GuardModel: rodarT12
p = RAIZ / "ios/GuardFF/Core/GuardModel.swift"
t = p.read_text(encoding="utf-8")
if "rodarT12" not in t:
    t = t.replace("    @MainActor\n    func encerrarPartida() async {", '''    @MainActor
    func rodarT12() async -> (jsonl: String, resumo: String) {
        await DiagnosticoT12.executar(deviceID: deviceID, api: api)
    }

    @MainActor
    func encerrarPartida() async {''')
p.write_text(t, encoding="utf-8")

# project.yml: flag
p = RAIZ / "ios/project.yml"
t = p.read_text(encoding="utf-8")
if "DiagT12" not in t:
    t = t.replace("        DiagT1: false", "        DiagT1: false\n        DiagT12: false")
p.write_text(t, encoding="utf-8")

# GuardView: menu - adiciona sheet/estado
p = RAIZ / "ios/GuardFF/UI/GuardView.swift"
t = p.read_text(encoding="utf-8")
if "mostrarT12" not in t:
    t = t.replace("    @State private var mostrarT1 = false",
                  "    @State private var mostrarT1 = false\n    @State private var mostrarT12 = false")
    t = t.replace('''                        if (Bundle.main.object(forInfoDictionaryKey: "DiagT1") as? Bool) == true {''',
                  '''                        if (Bundle.main.object(forInfoDictionaryKey: "DiagT12") as? Bool) == true {
                            Button {
                                mostrarT12 = true
                            } label: {
                                Label("Diagnóstico T12", systemImage: "waveform.path.ecg")
                            }
                        }
                        if (Bundle.main.object(forInfoDictionaryKey: "DiagT1") as? Bool) == true {''')
    t = t.replace('''        .sheet(isPresented: $mostrarT1) {
            DiagnosticoT1View(modelo: modelo)
        }''',
                  '''        .sheet(isPresented: $mostrarT1) {
            DiagnosticoT1View(modelo: modelo)
        }
        .sheet(isPresented: $mostrarT12) {
            DiagnosticoT12View(modelo: modelo)
        }''')
p.write_text(t, encoding="utf-8")

print("ok: T12 cliente")
