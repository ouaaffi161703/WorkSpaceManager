#!/usr/bin/env bash
# Instala en ./.tools las herramientas de la CI local (binarios de GitHub Releases,
# sin necesidad de permisos de administrador).
set -euo pipefail
mkdir -p .tools
cd .tools
arch=$(uname -m); [[ "$arch" == "aarch64" || "$arch" == "arm64" ]] && a=arm64 || a=x64; [[ $a == x64 ]] && sa=amd64 || sa=arm64

if [[ ! -x gitleaks ]]; then
  curl -sSL "https://github.com/gitleaks/gitleaks/releases/download/v8.21.2/gitleaks_8.21.2_linux_${a}.tar.gz" | tar -xz gitleaks
fi
if [[ ! -x syft ]]; then
  curl -sSL "https://github.com/anchore/syft/releases/download/v1.18.1/syft_1.18.1_linux_${sa}.tar.gz" | tar -xz syft
fi
./gitleaks version
./syft version | head -n 2
if ! command -v semgrep >/dev/null; then
  echo "Semgrep no está instalado. Instálalo con: python3 -m pip install --user semgrep  (o usa Docker)"
fi
if ! command -v dotnet >/dev/null; then
  echo "El SDK de .NET 8 no está instalado. Instálalo con:"
  echo "  curl -sSL https://dot.net/v1/dotnet-install.sh | bash -s -- --channel 8.0 && export PATH=\$HOME/.dotnet:\$PATH"
fi
