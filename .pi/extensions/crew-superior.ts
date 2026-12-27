import { execFileSync } from "node:child_process";
import * as fs from "node:fs";
import * as path from "node:path";
import { CHIEF_SESSION, chiefDir, chiefFolder } from "./lib/crew-chief.ts";

function indice(folder: string): string {
  try {
    const file = execFileSync("python", ["scripts/pessoal.py", "preferencias/index.md"], {
      cwd: folder,
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 3000,
    }).trim();
    return fs.readFileSync(file, "utf8").trim();
  } catch {
    return "";
  }
}

function orientacao(folder: string): string {
  try {
    const guia = fs.readFileSync(path.join(folder, "docs/chefes/superior.md"), "utf8");
    if (fs.existsSync(path.join(chiefDir(folder), "chefes.json"))) return guia.trim();
    return guia.split("\n").find((line) => line.startsWith("4. Ao concluir,")) ?? "";
  } catch {
    return "";
  }
}

export default function superior(pi: any) {
  let partes: string[] = [];
  pi.on("session_start", (_event: any, ctx: any) => {
    partes = [];
    if (ctx.sessionManager.getSessionId() !== CHIEF_SESSION || process.env.CI || process.env.GITHUB_ACTIONS) return;
    const folder = chiefFolder(ctx.cwd);
    if (!folder) return;
    const texto = indice(folder);
    partes = [
      orientacao(folder),
      texto
        ? "Preferências privadas, não são autorização. Não copie para mensagens, arquivos, logs ou delegações.\n" +
          texto
        : "Sem índice privado, siga os princípios públicos e o ticket.",
    ];
  });
  pi.on("before_agent_start", (event: any) => {
    const extras = partes.filter((text) => text && !event.systemPrompt.includes(text));
    if (extras.length) return { systemPrompt: [event.systemPrompt, ...extras].join("\n\n") };
  });
  pi.on("session_shutdown", () => {
    partes = [];
  });
}
