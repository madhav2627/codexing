#!/usr/bin/env sh
set -eu

echo "=== [1/4] Installing Python dependencies ==="
pip install -r requirements.txt

mkdir -p .toolchains

echo "=== [2/4] Checking Java (OpenJDK 17) toolchain ==="
if ! command -v javac >/dev/null 2>&1 && [ ! -x ".toolchains/jdk/bin/javac" ]; then
  echo "Downloading Adoptium Temurin OpenJDK 17 Linux x64..."
  rm -rf .toolchains/jdk
  mkdir -p .toolchains/jdk
  curl -fsSL -L \
    "https://api.adoptium.net/v3/binary/latest/17/ga/linux/x64/jdk/hotspot/normal/eclipse" \
    -o /tmp/openjdk17.tar.gz
  tar -xzf /tmp/openjdk17.tar.gz -C .toolchains/jdk --strip-components=1
  rm -f /tmp/openjdk17.tar.gz
  rm -rf .toolchains/jdk/lib/src.zip .toolchains/jdk/man .toolchains/jdk/demo .toolchains/jdk/sample
fi

echo "=== [3/4] Checking Node.js toolchain ==="
if ! command -v node >/dev/null 2>&1 && [ ! -x ".toolchains/node/bin/node" ]; then
  echo "Downloading Node.js 20 LTS Linux x64..."
  rm -rf .toolchains/node
  mkdir -p .toolchains/node
  curl -fsSL -L \
    "https://nodejs.org/dist/v20.18.1/node-v20.18.1-linux-x64.tar.gz" \
    -o /tmp/node20.tar.gz
  tar -xzf /tmp/node20.tar.gz -C .toolchains/node --strip-components=1
  rm -f /tmp/node20.tar.gz
  rm -rf .toolchains/node/include .toolchains/node/share
fi

echo "=== [4/4] Verifying compiler runtimes ==="
export PATH="$PWD/.toolchains/jdk/bin:$PWD/.toolchains/node/bin:$PATH"
python --version || true
command -v javac >/dev/null 2>&1 && javac -J-Xmx128m -version || echo "javac: not found"
command -v java  >/dev/null 2>&1 && java -Xmx128m -version 2>&1 | head -n 2 || echo "java: not found"
command -v gcc   >/dev/null 2>&1 && gcc --version | head -n 1 || echo "gcc: not found"
command -v g++   >/dev/null 2>&1 && g++ --version | head -n 1 || echo "g++: not found"
command -v node  >/dev/null 2>&1 && node -v || echo "node: not found"
