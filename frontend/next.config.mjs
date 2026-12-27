import fs from "node:fs";
import path from "node:path";

// Load variables strictly from the single root e:\CStudio\.env file
const rootEnvPath = path.resolve(process.cwd(), "..", ".env");
const envVars = {};
if (fs.existsSync(rootEnvPath)) {
  const lines = fs.readFileSync(rootEnvPath, "utf-8").split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const eqIdx = trimmed.indexOf("=");
    if (eqIdx > 0) {
      const key = trimmed.slice(0, eqIdx).trim();
      const val = trimmed.slice(eqIdx + 1).trim();
      envVars[key] = val;
    }
  }
}

/** @type {import('next').NextConfig} */
const nextConfig = {
  env: {
    NEXT_PUBLIC_API_URL: envVars.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8899",
  },
};

export default nextConfig;
