// Simple CORS proxy for Berghain Challenge API
// Usage: node proxy.js (defaults to port 8080)

const http = require('http');
const https = require('https');
const url = require('url');

const TARGET_ORIGIN = 'https://berghain.challenges.listenlabs.ai';
const PORT = process.env.PORT || 8080;

function addCors(res){
  res.setHeader('Access-Control-Allow-Origin','*');
  res.setHeader('Access-Control-Allow-Methods','GET,POST,OPTIONS');
  res.setHeader('Access-Control-Allow-Headers','Content-Type,Authorization,Accept');
  res.setHeader('Access-Control-Max-Age','86400');
}

const server = http.createServer((req, res) => {
  if(req.method === 'OPTIONS') { addCors(res); res.writeHead(204); return res.end(); }

  const parsed = url.parse(req.url, true);
  // Only allow the two API endpoints for safety
  if(!/^(\/new-game|\/decide-and-next)/.test(parsed.pathname)){
    addCors(res);
    res.writeHead(404, {'Content-Type':'application/json'});
    return res.end(JSON.stringify({error:'Unsupported path'}));
  }

  const targetUrl = TARGET_ORIGIN + parsed.path;
  const target = url.parse(targetUrl);

  const options = {
    hostname: target.hostname,
    path: target.path,
    protocol: target.protocol,
    method: 'GET',
    headers: {
      'User-Agent': 'local-proxy/1.0',
      'Accept': 'application/json'
    }
  };

  const proxyReq = https.request(options, proxyRes => {
    let data = [];
    proxyRes.on('data', c => data.push(c));
    proxyRes.on('end', () => {
      addCors(res);
      const body = Buffer.concat(data);
      res.writeHead(proxyRes.statusCode || 500, {'Content-Type': proxyRes.headers['content-type']||'application/json'});
      res.end(body);
    });
  });
  proxyReq.on('error', err => {
    addCors(res);
    res.writeHead(502, {'Content-Type':'application/json'});
    res.end(JSON.stringify({error:'Bad gateway', detail: err.message}));
  });
  proxyReq.end();
});

server.listen(PORT, () => {
  console.log(`Proxy listening on http://localhost:${PORT} -> ${TARGET_ORIGIN}`);
});
