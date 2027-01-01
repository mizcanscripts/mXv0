# Run on UserLAnd (Linux terminal)

This is the **deobfuscator**, not the Windows `leakD-rs.exe` obfuscator. It is a portable Python program; no Windows compatibility layer, Rust compiler, Cargo build, or pip packages are needed.

## 1. Install Python in your UserLAnd distro

For Ubuntu or Debian:

```sh
sudo apt update
sudo apt install -y python3
```

Python 3.8 or newer is required.

## 2. Run the deobfuscator

From this folder:

```sh
python3 deobf.py /path/to/obfuscated.lua -o /path/to/recovered.lua
```

Optional VM disassembly:

```sh
python3 deobf.py /path/to/obfuscated.lua -o /path/to/recovered.lua --disasm /path/to/recovered.disasm.txt
```

You can also use the included launcher:

```sh
chmod +x prom-rust-deobf
./prom-rust-deobf --help
./prom-rust-deobf /path/to/obfuscated.lua -o /path/to/recovered.lua
```

The CLI accepts Lua 5.1 and Luau source. If no `-o` path is supplied, it writes `output/<input-name>.deobf.<extension>` in this folder. The analysis is static; it does not execute the submitted script.

## Memory note

Very large inputs need substantial memory: the upstream project documents about 1 GB of memory for a 12 MB obfuscated source. Start with smaller files on a low-memory Android device. Original comments and local names removed by the obfuscator cannot be recovered exactly; names are reconstructed where possible. Review output and warnings before use.

## Included material

This folder includes the complete deobfuscator source, sample inputs/outputs, tests, MIT license, and the separate Prometheus-Rust VM-template license. See `README.md` for supported presets, architecture, tests, and limitations.
