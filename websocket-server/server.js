const http = require("http");
const { WebSocketServer, WebSocket } = require("ws");
const PORT = process.env.WS_PORT || 3001;
const send = (obj) => wss.clients.forEach((c) => c.readyState === WebSocket.OPEN && c.send(JSON.stringify({ ts: new Date().toISOString(), online: wss.clients.size, ...obj })));
const server = http.createServer((req, res) => {
  if (req.method === "POST" && req.url === "/notify") {
    let body = "";
    req.on("data", (d) => (body += d));
    req.on("end", () => { try { send({ type: "notification", ...JSON.parse(body) }); res.writeHead(204); } catch { res.writeHead(400); } res.end(); });
  } else { res.writeHead(404); res.end(); }
});
const wss = new WebSocketServer({ server });
wss.on("connection", (ws) => { send({ type: "presence" }); ws.on("close", () => send({ type: "presence" })); });
setInterval(() => send({ type: "push", message: "Sinkronisasi berkala" }), 5000);
server.listen(PORT, () => console.log("WebSocket server di port " + PORT));
