#!/usr/bin/env bash
# Guard FF — provisionamento do VPS (Debian 12). Idempotente.
# Uso: DOMINIO=ffguard.suaorg.com DNS_DOMINIO=dns.suaorg.com bash provision.sh
set -euo pipefail

DOMINIO="${DOMINIO:?defina DOMINIO}"
DNS_DOMINIO="${DNS_DOMINIO:?defina DNS_DOMINIO}"
REPO="${REPO:-/opt/ffguard}"

if [[ $EUID -ne 0 ]]; then
  echo "rode como root" >&2
  exit 1
fi

echo "== pacotes base"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl gnupg lsb-release jq sqlite3 tcpdump \
  strongswan strongswan-swanctl charon-systemd \
  nftables unbound caddy \
  python3 python3-venv python3-pip \
  systemd-timesyncd

echo "== repositório do Zeek"
if ! command -v zeek >/dev/null 2>&1; then
  install -d -m 0755 /etc/apt/keyrings
  curl -fsSL "https://download.opensuse.org/repositories/security:zeek/Debian_12/Release.key" \
    | gpg --dearmor -o /etc/apt/keyrings/zeek.gpg
  echo "deb [signed-by=/etc/apt/keyrings/zeek.gpg] http://download.opensuse.org/repositories/security:/zeek/Debian_12/ /" \
    > /etc/apt/sources.list.d/zeek.list
  apt-get update
  apt-get install -y --no-install-recommends zeek
fi

echo "== usuário e diretórios"
id -u ffguard >/dev/null 2>&1 || useradd --system --home /var/lib/ffguard --shell /usr/sbin/nologin ffguard
install -d -o ffguard -g ffguard -m 0750 /var/lib/ffguard /var/lib/ffguard/prints
install -d -m 0755 /var/log/zeek /etc/nftables.d /etc/swanctl/conf.d
touch /etc/nftables.d/00-vazio.nft

echo "== sysctl de roteamento"
cat > /etc/sysctl.d/90-ffguard.conf <<'EOF'
net.ipv4.ip_forward = 1
net.ipv6.conf.all.forwarding = 1
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0
EOF
sysctl --system >/dev/null

echo "== interface xfrm (tráfego decifrado para o Zeek)"
install -m 0644 "$REPO/vps/systemd/xfrm0.netdev" /etc/systemd/network/xfrm0.netdev
install -m 0644 "$REPO/vps/systemd/xfrm0.network" /etc/systemd/network/xfrm0.network
systemctl enable --now systemd-networkd

echo "== nftables"
install -m 0644 "$REPO/vps/nftables.conf" /etc/nftables.conf
systemctl enable --now nftables

echo "== unbound (DoT para o perfil)"
install -d -m 0750 /etc/unbound/tls
install -m 0644 "$REPO/vps/unbound.conf" /etc/unbound/unbound.conf.d/ffguard.conf
install -m 0755 "$REPO/vps/sync-certs.sh" /usr/local/sbin/ffguard-sync-certs
install -m 0644 "$REPO/vps/systemd/ffguard-certs.service" /etc/systemd/system/
install -m 0644 "$REPO/vps/systemd/ffguard-certs.timer" /etc/systemd/system/
systemctl enable --now unbound
systemctl enable --now ffguard-certs.timer

echo "== Caddy"
install -m 0644 "$REPO/vps/Caddyfile" /etc/caddy/Caddyfile
sed -i "s/ffguard\\.exemplo\\.br/$DOMINIO/g; s/dns\\.exemplo\\.br/$DNS_DOMINIO/g" /etc/caddy/Caddyfile
install -d -m 0755 /srv/ffguard
cp -r "$REPO/pwa" /srv/ffguard/pwa
systemctl enable --now caddy

echo "== servidor Guard FF"
if [[ ! -d "$REPO/server/.venv" ]]; then
  python3 -m venv "$REPO/server/.venv"
fi
"$REPO/server/.venv/bin/pip" install --upgrade pip
"$REPO/server/.venv/bin/pip" install -r "$REPO/server/requirements.txt"

if [[ ! -f /etc/ffguard.env ]]; then
  install -m 0640 "$REPO/server/config.example.env" /etc/ffguard.env
  sed -i "s/^FFGUARD_TOKEN=.*/FFGUARD_TOKEN=$(openssl rand -hex 32)/" /etc/ffguard.env
  sed -i "s/^FFGUARD_ADMIN_PASS=.*/FFGUARD_ADMIN_PASS=$(openssl rand -hex 12)/" /etc/ffguard.env
  echo "!! edite /etc/ffguard.env: webhook do Discord e senha do painel"
fi
chown root:ffguard /etc/ffguard.env
chmod 0640 /etc/ffguard.env

install -m 0644 "$REPO/server/deploy/ffguard.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ffguard

echo "== strongSwan"
install -m 0644 "$REPO/vps/swanctl/swanctl.conf" /etc/swanctl/swanctl.conf
install -m 0644 "$REPO/vps/strongswan-charon.conf" /etc/strongswan.d/ffguard.conf
install -m 0600 /dev/null /etc/swanctl/conf.d/ffguard-players.conf
systemctl enable --now strongswan

echo "== Zeek + ingest"
install -m 0644 "$REPO/vps/zeek/local.zeek" /opt/ffguard/vps/zeek/local.zeek
install -m 0644 "$REPO/vps/systemd/zeek-ffguard.service" /etc/systemd/system/
install -m 0644 "$REPO/vps/systemd/ffguard-ingest.service" /etc/systemd/system/
systemctl daemon-reload

if command -v zkg >/dev/null 2>&1; then
  zkg install zeek-ja4 --force || echo "aviso: instale o plugin JA4 manualmente (zkg install zeek-ja4)"
fi

systemctl enable --now zeek-ffguard
systemctl enable --now ffguard-ingest

echo "== done"
echo "API:    https://$DOMINIO/api/saude"
echo "Painel: https://$DOMINIO/admin"
echo "DoT:    $DNS_DOMINIO:853"
echo "Próximo passo: vps/gen_players.py e profile/gen_profile.py"
