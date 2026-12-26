import { execFile } from "node:child_process";
import { fileURLToPath } from "node:url";

const SCRIPT = fileURLToPath(new URL("../../scripts/crew_suite.py", import.meta.url));
const PARECE_SUITE = /\bunittest\b|--tudo\b/;
const ESPERA_MS = 15000;

function recusa(comando: string, pasta: string): Promise<string> {
  return new Promise((resolver) => {
    const filho = execFile("python3", [SCRIPT], { timeout: ESPERA_MS }, (erro, saida) => resolver(erro ? "" : saida));
    filho.stdin?.on("error", () => resolver(""));
    filho.stdin?.end(JSON.stringify({ comando, pasta }));
  });
}

async function barrar(event: any, ctx: any) {
  if (event.toolName !== "bash" || process.env.CREW_CHIEF_AQUI !== "1") return;
  const comando = String(event.input?.command ?? "");
  if (!PARECE_SUITE.test(comando)) return;
  const motivo = await recusa(comando, ctx?.cwd ?? process.cwd()).catch(() => "");
  if (motivo) return { block: true, reason: motivo };
}

export default function (pi: any) {
  pi.on("tool_call", barrar);
}
