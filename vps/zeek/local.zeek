# Guard FF — Zeek no tráfego decifrado do túnel (xfrm0).
# Base sem dependência de plugin. Para JA4 veja ja4.zeek ao lado.

@load base/protocols/conn
@load base/protocols/ssl
@load base/protocols/dns

redef LogAscii::use_json = T;
redef Site::local_nets += { 10.66.0.0/16 };

# Reduz ruído: só o que interessa para o veredito.
redef SSL::disable_analyzer_after_detection = F;

event zeek_init() {
	if ( ! reading_traces() )
		print "Guard FF: sniffando xfrm0 — tráfego decifrado do túnel IKEv2";
}
