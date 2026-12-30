import http from "k6/http";
import { check, sleep } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const PASSWORD = "senha-de-teste-1";
const JSON_HEADERS = { "Content-Type": "application/json" };

export const options = {
  vus: Number(__ENV.VUS || 10), // quantidade de usuarios
  duration: __ENV.DURATION || "30s",
  iterations: Number(__ENV.ITERATIONS || 100),
  // Sem isto o k6 apaga o cookie de sessão a cada iteração.
  noCookiesReset: true, //cookies usam o httponly
  thresholds: {
    checks: ["rate>0.99"],
    http_req_failed: ["rate<0.01"],
    // O login usa argon2, lento de propósito: medido separado do feed.
    "http_req_duration{name:login}": ["p(95)<1500"],
    "http_req_duration{name:feed}": ["p(95)<500"],
    "http_req_duration{name:publish}": ["p(95)<500"],
  },
};

function request(method, path, name, body) {
  const payload = body ? JSON.stringify(body) : null;
  return http.request(method, `${BASE_URL}${path}`, payload, { headers: JSON_HEADERS, tags: { name } });
}

let loggedIn = false;

export default function () {
  // Cada usuário virtual cria a própria conta e reaproveita a sessão.
  if (!loggedIn) {
    const credentials = { username: `k6_${__VU}_${Date.now()}`, password: PASSWORD };
    const created = request("POST", "/register", "register", credentials);
    const session = request("POST", "/login", "login", credentials);
    loggedIn = check(created, { "register 201": (r) => r.status === 201 })
      && check(session, { "login 200": (r) => r.status === 200 });
    if (!loggedIn) {
      sleep(1);
      return;
    }
  }

  check(request("GET", "/posts", "feed"), { "feed 200": (r) => r.status === 200 });

  if (Math.random() < 0.1) {
    const post = request("POST", "/posts", "publish", { content: "post de carga" });
    check(post, { "publish 201": (r) => r.status === 201 });
  }

  sleep(1);
}
