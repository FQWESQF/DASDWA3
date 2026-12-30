-- Upload Lunatic.luau v1.7.0 to your repository before running this loader.
-- Run before your own save workflow; third-party tools may use private/cached APIs.
local env = getgenv()
env.LunaticConfig = env.LunaticConfig or {}
env.LunaticConfig.FormatLayout = true
env.LunaticConfig.InstallGlobals = true
local LunaUX = loadstring(game:HttpGet("https://raw.githubusercontent.com/Lunatic-FQWESQF/Lunatic-Decompiler/main/Lunatic.luau?v=1.7.0"))()
assert(LunaUX.Version == "1.7.0", "Expected v1.7.0. Upload the new Lunatic.luau to main first, then retry after GitHub updates.")
LunaUX.installGlobals()
local status = LunaUX.getIntegrationStatus()
print("Lunatic", status.version, "layout enabled:", status.layoutEnabled, "global registered:", status.globalDecompileIsLunatic)
return LunaUX
