#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
managed="${1:-$HOME/Library/Application Support/Steam/steamapps/common/RollerCoaster Tycoon World/RollerCoaster Tycoon World_Data/Managed}"
configuration="${2:-Release}"
sdk="$PWD/.local/runtime/bepinex-sdk"
package="$(python3 -c 'import launcher; print(launcher.asset("bepinex.zip"))')"
mkdir -p "$sdk"
unzip -oq "$package" 'BepInEx/core/*' -d "$sdk"
dotnet="$PWD/.local/runtime/dotnet/dotnet"
if [[ ! -x "$dotnet" ]]; then
    dotnet=dotnet
fi
"$dotnet" build patches/Rctw.Diagnostics.csproj -c "$configuration" -p:GameManaged="$managed"
