/** Serve the Vite build and stream same-origin API requests to FastAPI. */
import http from 'node:http';
import https from 'node:https';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {isIP} from 'node:net';

const dist = fileURLToPath(new URL('./dist/', import.meta.url));
const backend = new URL(process.env.API_INTERNAL_URL || 'http://127.0.0.1:8000');
const mime = {'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.ico':'image/x-icon','.woff2':'font/woff2'};

const server = http.createServer((request, response) => {
  response.setHeader('X-Content-Type-Options','nosniff');
  response.setHeader('X-Frame-Options','DENY');
  response.setHeader('Referrer-Policy','same-origin');
  response.setHeader('Permissions-Policy','camera=(), microphone=(), geolocation=()');
  response.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'");
  if (request.url.startsWith('/api/')) {
    const maximum=2_000_000;
    if (Number(request.headers['content-length']||0)>maximum) {response.writeHead(413);response.end();return;}
    const headers={...request.headers,host:backend.host};
    for(const name of ['connection','proxy-connection','keep-alive','upgrade','te','trailer','transfer-encoding','x-forwarded-for','x-forwarded-proto','forwarded']) delete headers[name];
    const candidate=process.env.TRUST_PROXY==='true'?request.headers['x-cortex-client-ip']:request.socket.remoteAddress;
    headers['x-cortex-client-ip']=typeof candidate==='string'&&isIP(candidate)?candidate:request.socket.remoteAddress;
    const transport = backend.protocol === 'https:' ? https : http;
    const upstream = transport.request({hostname:backend.hostname,port:backend.port,method:request.method,path:backend.pathname.replace(/\/$/,'')+request.url.slice(4),headers}, result => {
      response.writeHead(result.statusCode, result.headers);
      result.pipe(response);
    });
    upstream.on('error', () => {
      if (response.writableEnded) return;
      if (response.headersSent) {response.destroy();return;}
      response.writeHead(502, {'Content-Type':'application/json'});
      response.end(JSON.stringify({detail:'Backend unavailable'}));
    });
    upstream.setTimeout(30000,()=>upstream.destroy());
    let received=0;
    request.on('data',chunk=>{received+=chunk.length;if(received>maximum){response.writeHead(413);response.end();upstream.destroy();}});
    request.on('aborted', () => upstream.destroy());
    response.on('close', () => upstream.destroy());
    request.pipe(upstream);
    return;
  }
  if (!['GET','HEAD'].includes(request.method)) {
    response.writeHead(405); response.end(); return;
  }
  let pathname;
  try { pathname = decodeURIComponent(new URL(request.url,'http://localhost').pathname); }
  catch { response.writeHead(400); response.end(); return; }
  let file = path.resolve(dist, '.' + pathname);
  if (file !== path.resolve(dist) && !file.startsWith(path.resolve(dist)+path.sep)) {
    response.writeHead(403); response.end(); return;
  }
  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
    if (pathname.startsWith('/assets/')) { response.writeHead(404); response.end(); return; }
    file = path.join(dist,'index.html');
  }
  if (!fs.existsSync(file)) {
    response.writeHead(503,{'Content-Type':'text/plain'}); response.end('Build the frontend with npm run build first.'); return;
  }
  response.writeHead(200,{'Content-Type':mime[path.extname(file)] || 'application/octet-stream','X-Content-Type-Options':'nosniff','Cache-Control':pathname.startsWith('/assets/')?'public, max-age=31536000, immutable':'no-cache'});
  if (request.method === 'HEAD') response.end();
  else fs.createReadStream(file).on('error',()=>response.destroy()).pipe(response);
});
server.headersTimeout=10000;
server.requestTimeout=30000;
server.keepAliveTimeout=5000;
for(const name of ['SIGINT','SIGTERM'])process.on(name,()=>{server.close(()=>process.exit(0));setTimeout(()=>process.exit(0),10000).unref();});

server.listen(Number(process.env.PORT || 3000),process.env.HOSTNAME || '127.0.0.1',()=>console.log(`Cortex frontend: http://${process.env.HOSTNAME || '127.0.0.1'}:${process.env.PORT || 3000}`));
