// Avalia uma expressão JavaScript numa aba do navegador pelo protocolo de depuração (CDP).
// Uso: node cdp_avaliar.mjs <webSocketDebuggerUrl>   (a expressão chega pela entrada padrão)
// Saída: o "result" do Runtime.evaluate em JSON. Só para os testes da aba Configurações.
import { readFileSync } from "node:fs";

const expressao = readFileSync(0, "utf8");
const s = new WebSocket(process.argv[2]);
const prazo = setTimeout(() => { console.error("sem resposta do navegador"); process.exit(3); }, 20000);
s.onopen = () => s.send(JSON.stringify({ id: 1, method: "Runtime.evaluate",
  params: { expression: expressao, awaitPromise: true, returnByValue: true } }));
s.onmessage = (m) => {
  const d = JSON.parse(m.data);
  if (d.id !== 1) return;
  clearTimeout(prazo);
  process.stdout.write(JSON.stringify(d.result ?? d));
  s.close();
  process.exit(0);
};
s.onerror = (e) => { console.error(String(e.message || e)); process.exit(2); };
