#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
managed="${1:-$HOME/Library/Application Support/Steam/steamapps/common/RollerCoaster Tycoon World/RollerCoaster Tycoon World_Data/Managed}"
out="$PWD/.local/analysis"
export DOTNET_ROOT="$PWD/.local/runtime/dotnet"
ilspy="$PWD/.local/runtime/ilspy/ilspycmd"
mkdir -p "$out"
if [[ ! -x "$ilspy" || ! -x "$DOTNET_ROOT/dotnet" ]]; then
    curl -fsSL https://dot.net/v1/dotnet-install.sh -o "$out/dotnet-install.sh"
    bash "$out/dotnet-install.sh" --version 10.0.100 --install-dir "$DOTNET_ROOT"
    "$DOTNET_ROOT/dotnet" tool install ilspycmd --version 11.0.0.9375 --tool-path "$(dirname "$ilspy")"
fi

rea() { npx --yes rea-agents@6.10.1 "$@"; }
assembly="$managed/Assembly-CSharp.dll"
rea inspect-managed-artifact "$assembly" --json > "$out/Assembly-CSharp.dll.rea.json"
rea inspect-managed-artifact "$managed/mscorlib.dll" --json > "$out/mscorlib.dll.rea.json"
rea inspect-managed-native-boundaries "$assembly" --max-metadata-representation-bytes 536870912 --json > "$out/native-boundaries-full.rea.json"
rea inspect-managed-members "$assembly" --type Assets.Scripts.App.GameSaveLoad --type Assets.Scripts.App.Autosave \
    --max-metadata-representation-bytes 536870912 --json > "$out/save-members.rea.json"

"$ilspy" --disable-updatecheck -l c "$assembly" > "$out/classes.txt"
for type in Assets.Scripts.App.GameSaveLoad Assets.Scripts.App.Autosave \
    Assets.Scripts.Backend.Game.SaveLoad.Data.SaveGame Assets.Scripts.Backend.Game.SaveLoad.SaveSystem \
    'Assets.Scripts.Backend.Game.SaveLoad.SaveBase`1' Assets.Scripts.App.Threading.ThreadedJob \
    Assets.Scripts.App.Threading.DataObjectSyncJob Assets.Scripts.App.Threading.TerrainSyncJob \
    Assets.Scripts.App.Threading.ParkDataSyncJob Assets.Scripts.App.Threading.StoryDataObjectSyncJob \
    Assets.Scripts.Backend.Shared.GameConstants Assets.Scripts.Backend.Game.Logic.DataSerialization \
    Assets.Scripts.Backend.AI.Logic.Pathfinding.PathFinding Assets.Scripts.AI.AISystem \
    Assets.Scripts.Backend.Game.Logic.SteamLinkController Nvizzio.SteamLink.Logic.SteamLinkUser; do
    "$ilspy" --disable-updatecheck -r "$managed" -t "$type" "$assembly" > "$out/${type##*.}.cs"
done
printf 'Local evidence: %s\n' "$out"
