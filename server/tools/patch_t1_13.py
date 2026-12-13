"""Ajustes do T1 13 passos: await, passo 5 e manifesto."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent

# 1) await nas chamadas de finalizar
p = RAIZ / "ios/GuardFF/UI/DiagnosticoT1.swift"
t = p.read_text(encoding="utf-8")
t = t.replace("return finalizar(etapas, inicio:", "return await finalizar(etapas, inicio:")

# 2) Laudo ganha contagem do SuperBlob e offset do CodeDirectory
t = t.replace(
    "        var assinaturaTamanho: Int\n        var fatia: String\n",
    "        var assinaturaTamanho: Int\n        var fatia: String\n"
    "        var entradasSuperBlob: Int\n        var cdOffset: Int\n",
)
t = t.replace(
    "                     assinaturaTamanho: assinaturaTamanho, fatia: fatia)",
    "                     assinaturaTamanho: assinaturaTamanho, fatia: fatia,\n"
    "                     entradasSuperBlob: quantidade, cdOffset: cdOffset)",
)

# 3) passo 5 — andar o SuperBlob
alvo = '            registrar(4, "PASS",'
novo = ('            registrar(4, "PASS",')
t = t.replace(
    '            registrar(6, "PASS",',
    '            registrar(5, "PASS", "superblob=0xfade0cc0 entradas=\\(lido.entradasSuperBlob)",\n'
    '                      0, 0, "CodeDirectory em +\\(lido.cdOffset)")\n'
    '            registrar(6, "PASS",',
)

# 4) upload usa DiagReq direto
t = t.replace(
    '''    private static func assinarEEnviar(_ dados: Data, deviceID: String,
                                       api: APIClient) async throws -> Bool {
        try await api.enviarDiag(token: (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? "",
                                 linhas: String(data: dados, encoding: .utf8) ?? "", deviceID: deviceID)
        return true
    }''',
    '''    private static func assinarEEnviar(_ dados: Data, deviceID: String,
                                       api: APIClient) async throws -> Bool {
        let token = (Bundle.main.object(forInfoDictionaryKey: "FFGuardDiagToken") as? String) ?? ""
        guard !token.isEmpty else { return false }
        try await api.enviarDiag(DiagReq(deviceId: deviceID,
                                         linhas: String(data: dados, encoding: .utf8) ?? "",
                                         corpoB64: nil, sig: nil),
                                 token: token)
        return true
    }''',
)
p.write_text(t, encoding="utf-8")

# 5) APIClient: manifesto
p = RAIZ / "ios/GuardFF/Net/APIClient.swift"
t = p.read_text(encoding="utf-8")
if "func manifesto()" not in t:
    t = t.replace(
        "    func iniciarPartida(_ corpo: StartReq) async throws -> StartResp {",
        '''    struct ManifestoResp: Decodable {
        let completo: Bool
        let versao: String?
        let cdhashSha1: String?
        let cdhashSha256_20: String?
    }

    func manifesto() async throws -> ManifestoResp {
        try await get("manifesto", tipo: ManifestoResp.self)
    }

    func iniciarPartida(_ corpo: StartReq) async throws -> StartResp {''',
    )
p.write_text(t, encoding="utf-8")

print("ok: T1 13 passos ajustado")
