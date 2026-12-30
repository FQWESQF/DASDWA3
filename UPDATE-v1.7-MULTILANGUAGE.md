# Lunatic Decompiler 1.7.0 — separate language adapters

## What is actually working

This is Lunatic's own adapter/orchestration layer using licensed projects. It is NOT the original Oracle engine, a port of its algorithms, or a claim of identical reconstruction.

| Input | Engine / state | Current restriction |
|---|---|---|
| Lua 4.0 | Header recognized; adapter DISABLED | Candidate lua4dec failed behavioral tests; do not claim working source recovery |
| Lua 5.0 | unluac | Debug metadata required; 32-bit instruction layouts; matching compiler bundled |
| Lua 5.1 | unluac | Debug metadata required |
| Lua 5.2 | unluac | Debug metadata required |
| Lua 5.3 | unluac | Debug metadata required |
| Lua 5.4 | unluac | Debug metadata required |
| LuaJIT 2.0 (dump revision 1) | LJD | Unstripped dump required; experimental engine coverage |
| LuaJIT 2.1 (dump revision 2) | LJD | Unstripped dump required; experimental engine coverage |
| Luau | Existing LunaUX / Luacid path | Existing version/layout limitations; experimental v100 remains blocked |
| Oracle HTTP | Optional historical protocol adapter | Disabled without private backend key; NOT live-verified; Luau-only in this integration |

**Do not advertise full Lua 4.0–5.4 support.** The delivered implementation deliberately refuses Lua 4.0 and stripped standard Lua/LuaJIT, rather than returning known-bad reconstructions. Engine availability is not proof that an arbitrary chunk will work.

## Why stripped inputs are rejected

An initial 96-case synthetic investigation found wrong results in source that still compiled: extra returned values in stripped Lua branches, wrong loop results in stripped LuaJIT, and broken captures. Lua 4.0 also had failing debug-info cases. See tests/language-research-results.json for the initial failures.

The service now blocks the affected input categories:
- Lua 4.0 is recognized but disabled.
- An original Java guard checks the parsed standard-Lua prototype tree for stripped functions before allowing unluac reconstruction.
- LuaJIT's stripped dump flag is rejected before starting LJD.

After those gates, the 96 service cases contained **42 accepted debug-information cases with matching runtime stdout**, plus **54 rejected cases**. There were 6 accepted cases for each of Lua 5.0–5.4, LuaJIT 2.0 and LuaJIT 2.1. These cover arithmetic, loops, branches, tables, captures and side effects. The API itself NEVER executes an uploaded program. Only the synthetic test runs its own authored programs to compare observations.

This is a small regression suite, NOT a semantic proof, an Oracle comparison benchmark, or a guarantee that another script behaves identically. Every production response retains semanticValidated=false. Inputs with debug metadata can still expose untested engine bugs.

## Will every script match the supplied reference style?

**No.** Separate language support does not recover lost source names/comments or reproduce the example's control flow and callbacks. Lua 4.0, Lua 5.x, LuaJIT and Luau have different syntax and semantics. The adapters emit their native source dialect rather than inserting Luau-only syntax into standard Lua.

- Native dialect parser validates recovered source before a Lua/LuaJIT success is returned.
- The existing LuaU presentation cleaner still applies to Luau.
- The Luau lexical layout pass and heuristic diagnosis are NOT applied to Lua/LuaJIT outputs.
- No fabricated original names, line numbers, upvalues or comments are added.
- The unfinished reference AST reconstruction experiment is NOT enabled or shipped as a working feature.

## Install — existing local/native Lunatic backend

The update archive overlays the existing lunatic project directory. It includes:

- server.py, languages.py, engine_exec.py, oracle_adapter.py, hybrid.py, index.html, output.py
- Lunatic.luau 1.7.0 and checked Load-Lunatic.luau
- engine/languages/ with licensed engine/runtime artifacts and the original Java guard source
- licenses/languages/, tests and third-party source/provenance notes

Requirements: **Linux x86-64**, Python 3.9+ and Java 8+ (a newer Java works too). The engine JAR was compiled with --release 8. Resource limits use POSIX/Linux APIs. This update is not a Windows binary distribution. The prior Luau native engine and bundled Python runtime remain required for the existing Luau route; this update does not replace those with a new architecture.

1. Stop the old backend.
2. Extract the update into the existing Lunatic backend directory, preserving paths.
3. On systems that discard ZIP executable modes, run: `chmod +x engine/languages/lua*`.
4. Run `python server.py`.
5. Open port 8000. Select **Auto / per-dialect adapter**, then upload bytecode.

Auto sends standard Lua/LuaJIT to their own engines. Luau uses the existing hybrid path when both engines are installed, otherwise the existing LunaUX worker. Explicit LunaUX/Hybrid/Oracle choices remain Luau-only. CFG and disassembly for the new Lua/LuaJIT adapters are not implemented.

`GET /api/languages` reports installed/available adapters and restrictions. Detection checks binary headers, not file extensions. An explicit dialect mismatch is rejected. Unknown standard-Lua or LuaJIT revisions are not routed to Luau. Luau's version byte is only a candidate identification; its actual engine parser still must accept the chunk.

Example local API request:

```json
{
  "bytecode": "BASE64_OF_AUTHORIZED_BYTECODE",
  "mode": "decompile",
  "dialect": "auto",
  "engine": "auto"
}
```

The response includes dialect, outputDialect, extension, selectedEngine, syntaxValidated and semanticValidated. Standard Lua/LuaJIT outputs download as .lua; Luau outputs as .luau.

The new engine processes have wall-time/CPU/address-space/output-file bounds. These limits are NOT a security sandbox. Do not expose a parser for hostile inputs to the public internet without container isolation, authentication, aggregate resource limits and deployment hardening.

## GitHub/client replacement

For https://github.com/Lunatic-FQWESQF/Lunatic-Decompiler on main:
- Replace root Lunatic.luau and Load-Lunatic.luau.
- Update the backend separately. GitHub raw hosting cannot execute native engines.
- No GitHub push was performed here.

Before loading the client, configure your reachable backend:

```lua
getgenv().LunaticConfig = {
    Backend = "lunatic",
    BaseURL = "https://YOUR-DEPLOYED-BACKEND",
    Engine = "auto",
    Dialect = "auto",
    MaxRetries = 0,
    CacheSize = 0,
}
local LunaUX = loadstring(game:HttpGet("https://raw.githubusercontent.com/Lunatic-FQWESQF/Lunatic-Decompiler/main/Lunatic.luau?v=1.7.0"))()
assert(LunaUX.Version == "1.7.0", "Upload v1.7.0 first")
```

The URL above requires your upload first. The default hosted LunaUX/Luacid providers remain Luau-only. Raw standard Lua/LuaJIT is rejected client-side unless Backend="lunatic" is selected. Roblox client-accessible scripts are Luau; adding standard Lua support does not grant access to server-only scripts.

## Oracle research and optional integration

Verified public protocol sources:

1. Python wrapper: https://pypi.org/project/oracle.luau/ (1.0.5, January 13, 2025).
2. Its repository: https://github.com/ActualMasterOogway/oracle.luau at daff4947397fef4017176817000081688134f91f.
3. Public C# client corroborates the host and several options: https://gist.github.com/TheGreatSageEqualToHeaven/e242aee39f9ca91a2c19cb23b5eb1b90.
4. Original Oracle language claim and bytecode-dump account: https://devforum.roblox.com/t/datamodelpatch-builtinplugins-accurate-decompilation-of-robloxs-core-scripts-by-oracle-decompiler/3057969.

The historical wrapper uses POST https://oracle.mshq.dev/decompile, JSON fields script (base64) and decompilerOptions, and an Authorization Bearer key. The host's root redirected to a login page when inspected. No authenticated Oracle decompilation was attempted. Public clients do not publish Oracle's internal multi-language adapters or reconstruction engine. The Python client defaults to up to five concurrent requests, but this is a client setting, NOT a verified server quota or a recommendation to increase Roblox concurrency.

The original independently written oracle_adapter.py implements that protocol without embedding the GPL Python wrapper or any Oracle engine code. It:
- Reads ORACLE_API_KEY privately from the backend environment.
- Uses a fixed HTTPS endpoint, no redirect following, bounded response and timeout.
- Does not retry or automatically fall back to another provider.
- Reports HTTP/auth/rate-limit/engine errors without including private provider bodies in errors.
- Is only invoked when engine="oracle" is explicitly selected.
- Validates Oracle output with the existing official Luau compiler before returning success.

Set ORACLE_API_KEY using your hosting provider's secret/environment settings, then restart the backend. **Never place a real key in a client script, chat, a URL, logs or GitHub.** The UI shows Oracle unavailable until a key is configured; configured does not mean live verified.

Supported historical option names are validated separately in oracleOptions, including renamingType, inlineWhileConditions, showFunctionLineDefined, showFunctionDebugName, sugarLocalFunctions, sugarRecursiveLocalFunctions, sugarGlobalFunctions and sugarGenericFor. These options are sent to Oracle, NOT treated as implementations of Oracle's transformations in the local engines. Names/value compatibility may have changed since 2025; test current service access before relying on them.

The optional service must only receive code you are authorized to send to it. The local adapters otherwise make no third-party decompilation requests.

## Verification

- 96 real service fixture cases after gating: 42 accepted with matching synthetic runtime stdout, 54 rejected.
- 38 additional routing, malformed-header, timeout and historical Oracle-protocol mocked checks.
- Existing client/header tests, class rollback, dual-provider client tests and Luau layout tests passed.
- New client tests verify custom-backend routing, dialect metadata and no Luau formatting on standard Lua.
- Official Luau parser accepted client and checked loader; JavaScript syntax check passed.
- Local HTTP tests cover the new debug-information adapters. Existing Luau processing is still input/resource dependent; the Auto path uses hybrid whole-output selection when available.

NOT verified: original Oracle internals, authenticated Oracle service compatibility, full-language semantic equivalence, exact reference style, real Roblox/executor integration, or a whole-game crash-free export. This update is separate from Dex's 1.0.1 freeze safeguards and does not silently replace Dex's bundled client.
