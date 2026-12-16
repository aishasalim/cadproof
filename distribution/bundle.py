"""Assemble the five release targets into one offline MCP bundle."""
import hashlib
import json
from pathlib import Path
import tarfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

server = json.loads(Path("server.json").read_text())
version = server["version"]
manifest = {
    "manifest_version": "0.3",
    "name": "cadproof",
    "display_name": "Cadproof",
    "version": version,
    "description": server["description"],
    "author": {"name": "aishasalim"},
    "license": "MIT",
    "repository": {"type":"git","url":server["repository"]["url"]},
    "icon": "icon.png",
    "server": {
        "type":"node", "entry_point":"launch.cjs",
        "mcp_config":{"command":"node","args":["${__dirname}/launch.cjs"]}
    },
    "compatibility":{"platforms":["darwin","linux","win32"]}
}
out = Path("dist/cadproof.mcpb")
with ZipFile(out, "w", ZIP_DEFLATED) as bundle:
    bundle.writestr("manifest.json", json.dumps(manifest, indent=2))
    bundle.write("distribution/mcpb/launch.cjs","launch.cjs")
    bundle.write(".claude-plugin/icon.png","icon.png")
    bundle.write("LICENSE")
    files = list(Path("dist").glob("cadproof-*.tar.gz"))
    if len(files) != 5:
        raise ValueError("Expected five release archives")
    for archive in files:
        target = archive.name[len("cadproof-"):-len(".tar.gz")]
        exe = "cadproof.exe" if "windows" in target else "cadproof"
        with tarfile.open(archive) as f:
            info = ZipInfo(f"{target}/{exe}")
            info.external_attr = 0o100755 << 16
            bundle.writestr(info, f.extractfile(exe).read(), ZIP_DEFLATED)
server["packages"] = [{
    "registryType":"mcpb",
    "identifier": f'{server["repository"]["url"]}/releases/download/v{version}/cadproof.mcpb',
    "fileSha256":hashlib.sha256(out.read_bytes()).hexdigest(),
    "transport":{"type":"stdio"}
}]
Path("dist/server.json").write_text(json.dumps(server,indent=2)+"\n")
