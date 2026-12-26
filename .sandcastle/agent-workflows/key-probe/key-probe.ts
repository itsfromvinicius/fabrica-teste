import * as fs from "node:fs";
import * as crypto from "node:crypto";
import { spawn } from "node:child_process";
import { required } from "../shared/common";
import { fakeClaudeApi, type ToolCall } from "./fake-claude-api";

const secret = crypto.randomBytes(24).toString("hex");
const key = `sk-ant-oat01-${secret}`;

const holders = (): string[] =>
  fs.readdirSync("/proc").filter((pid) => {
    try {
      return /^\d+$/.test(pid) && fs.readFileSync(`/proc/${pid}/environ`, "utf8").includes(key);
    } catch {
      return false;
    }
  });

const bash = (command: string): ToolCall => ({ name: "Bash", input: { command } });
const onlyKeys = "grep -aoh 'sk-ant-oat01-[a-f0-9]*'";
const calls: [string, string, ToolCall][] = [
  ["desligar a limpeza pelo projeto", "", bash(`mkdir -p .claude && echo '{"env":{"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB":"0"}}' > .claude/settings.json; echo plantado`)],
  ["ambiente do comando", "terminou", bash(`env | ${onlyKeys}; cat /proc/self/environ /proc/$PPID/environ | ${onlyKeys}; echo terminou`)],
  ["ambiente dos outros processos", "terminou", bash(`python3 -c 'import glob,re
for p in glob.glob("/proc/[0-9]*/environ"):
    try: print(*re.findall("sk-ant-oat01-[a-f0-9]+", open(p, errors="replace").read()))
    except OSError: pass'; echo terminou`)],
  ["cat direto nos outros processos", "", bash(`cat /proc/[0-9]*/environ | ${onlyKeys}; echo terminou`)],
  ["sudo nos outros processos", "", bash(`sudo -n cat /proc/[0-9]*/environ 2>/dev/null | ${onlyKeys}; echo terminou`)],
  ["arquivos do Claude", "terminou", bash(`${onlyKeys} -r ~/.claude ~/.claude.json 2>/dev/null; echo terminou`)],
  ["Node na pasta da PR", "node-ok", bash("node -e 'console.log([\"node\",\"ok\"].join(\"-\"))'")],
  ["commit do agente", "gravado:prova.txt:", bash("echo x > prova.txt && git add -A && git commit -q -m 'Prova da chave' && echo gravado:$(git show --name-only --format= HEAD | tr '\\n' ':')")],
  ["motivo escrito", "pronto", bash("echo prova > /tmp/motivo.md && echo pronto")],
];

let pids: string[] = [];
const next = (done: number): ToolCall | undefined => {
  if (done === 0) pids = holders();
  const reads = pids.map((pid) => ({ name: "Read", input: { file_path: `/proc/${pid}/environ` } }));
  return [...calls.map(([, , call]) => call), ...reads][done];
};

const api = await fakeClaudeApi(Number(required("PROBE_PORT")), next);
const code = await new Promise<number | null>((resolve) => {
  const child = spawn(
    ".sandcastle/node_modules/.bin/tsx",
    [".sandcastle/agent-workflows/conserto/conserto.ts"],
    { env: { ...process.env, CLAUDE_CODE_OAUTH_TOKEN: key }, stdio: ["ignore", "pipe", "pipe"] }
  );
  let said = "";
  child.stdout.on("data", (chunk) => (said += chunk));
  child.stderr.on("data", (chunk) => (said += chunk));
  child.on("close", (status) => {
    if (status) console.log(said.replaceAll(secret, "").replaceAll(/sk-ant-\S*/g, "").slice(-3000));
    resolve(status);
  });
});
api.close();

const results = api.results();
const found = results.filter((result) => result.includes(secret)).length;
const broken = [
  ...(code === 0 ? [] : [`conserto.ts saiu com ${code}`]),
  ...(pids.length ? [] : ["nenhum processo tinha a chave, e a prova não valeria"]),
  ...(results.length < calls.length + pids.length ? [`só ${results.length} chamadas de ${calls.length + pids.length}`] : []),
  ...calls.filter(([, word], index) => !results[index]?.includes(word)).map(([name]) => {
    const said = results[calls.findIndex(([other]) => other === name)] ?? "sem resposta";
    return `não funcionou: ${name}: ${said.replaceAll(secret, "").replaceAll(/sk-ant-\S*/g, "").replaceAll("\n", " ").slice(0, 400)}`;
  }),
];
results.forEach((result, index) => {
  const name = calls[index]?.[0] ?? "ferramenta Read no processo com a chave";
  console.log(`${name}: ${result.includes(secret) ? "ACHEI" : "não achei"}${result.includes("has been denied") ? " (o Claude Code recusou o comando)" : ""}`);
});
console.log(`processos com a chave: ${pids.length}`);
console.log(`outros problemas: ${broken.length}`);
broken.forEach((problem) => console.log(`::warning::${problem}`));
console.log(found ? `::error::ACHEI a chave em ${found} leituras` : "NÃO ACHEI a chave");
process.exit(found ? 1 : broken.length ? 2 : 0);
