# Luraph v14.9 corpus checks

Test source: [terrorlua/obfuscator-samples, `Luraph/v14.9`](https://github.com/terrorlua/obfuscator-samples/tree/main/Luraph/v14.9) (13 files).

## Current status

The corpus was downloaded and statically inspected. The current mapper recognized one dispatcher/closure/maker in six samples; it did not find that shape in the other seven. No sample in this run completed a full static devirtualization. Some runs returned compact trace-assisted Luau, which is useful recovered behavior but is not equivalent to a complete source lift.

| Sample | Result |
| --- | --- |
| `03290706e5aa648f` | 3,123-byte compact trace-assisted Luau output; static output was rejected as VM/bootstrap scaffolding. |
| `4bd5bb4b7b9ea4a6` | 1,571-byte compact trace-assisted Luau output; static output was rejected as VM/bootstrap scaffolding. |
| `631388043b429e3c` | 2,629-byte compact trace-assisted Luau output; static output was rejected as VM/bootstrap scaffolding. |
| `62089de46e4f6be9` | Trace fallback only. Static walk stops at a symbolic numeric-for bound; the runtime path also hits a nil-call error. A full-round diagnostic run confirmed the same limitation. |
| `46cdb503b9c95349` | Timed out in a silent loop during tracing. |
| `8fc50722922dd3e7` | Timed out in a silent loop during tracing. |
| `e462eaaccbac09b0` | Timed out without output in the earlier attempt. |
| Other six files | Mapper did not identify a dispatcher/closure/maker shape; they were not fully devirtualized. |

The original large `MAIN.lua` mentioned in the bot error report, and the user's planned heavy script, were not available for testing.

## Unicode and bot-copy regression checks

- `harness.chunk_key()` and v14.9 `devirt.chunk_key()` now hash encoded source **bytes** and use byte length, matching Luau's `#src` behavior. They preserve Latin-1 byte-mapped input and fall back to UTF-8 for characters such as U+2014.
- Loadstring chunks are written as bytes through the same source-encoding fallback, avoiding a second strict Latin-1 failure.
- The changes are applied to the standalone engine, the bot's canonical `deobf_engine` copy, and the packaged `deobf_engine/bin` copy. The symbolic numeric-for error now reports source location and bound values in all three engine copies.
- Unit tests cover an em-dash chunk key and the standalone Unicode smoke run. Both bot CLI entrypoints also passed a v14.9 Unicode smoke input; the canonical bot CLI processed a public sample with an inserted em-dash comment without a `UnicodeEncodeError`.

Run the standalone checks from this directory with:

```sh
python3 -m unittest -v test_deobfuscator.py
```
