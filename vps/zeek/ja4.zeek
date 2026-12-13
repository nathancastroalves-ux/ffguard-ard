# Carregue este arquivo DEPOIS de instalar o plugin:
#   zkg install zeek-ja4
#   echo '@load /opt/ffguard/vps/zeek/ja4.zeek' >> /opt/ffguard/vps/zeek/local.zeek
#
# Sem o plugin, o ingest usa o campo `ja3` do ssl.log e o baseline JA4 fica vazio —
# a regra `ja4_divergente` simplesmente não dispara (nunca gera falso positivo).

@load ja4

redef JA4::enabled = T;
