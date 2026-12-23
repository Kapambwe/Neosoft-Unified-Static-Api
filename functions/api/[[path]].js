const ALLOWED_METHODS = "GET, HEAD, POST, OPTIONS";
const ALLOWED_HEADERS = "Accept, Content-Type, X-GeoAtlas-Scope, X-Correlation-ID, X-Geo-Contract-Version";

function corsHeaders() {
  return {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": ALLOWED_METHODS,
    "Access-Control-Allow-Headers": ALLOWED_HEADERS,
    "Access-Control-Max-Age": "86400",
    "Cache-Control": "public, max-age=60",
    "X-Content-Type-Options": "nosniff",
    "X-Robots-Tag": "noindex"
  };
}

function jsonResponse(body, status, extraHeaders = {}) {
  return new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: {
      ...corsHeaders(),
      "Content-Type": "application/json; charset=utf-8",
      ...extraHeaders
    }
  });
}

export async function onRequest(context) {
  const { request, env } = context;
  const method = request.method.toUpperCase();

  if (method === "OPTIONS") {
    return jsonResponse(null, 204);
  }
  const url = new URL(request.url);
  const catalogUrl = new URL("/route-catalog.json", url);
  const catalogResponse = await env.ASSETS.fetch(catalogUrl);
  if (!catalogResponse.ok) {
    return jsonResponse({
      type: "about:blank",
      title: "Fixture catalog unavailable",
      status: 503
    }, 503);
  }

  const catalog = await catalogResponse.json();
  const routeMethod = method === "HEAD" ? "GET" : method;
  const route = catalog.routes.find(item => {
    if (item.method !== routeMethod) return false;
    const expected = item.path.split("/");
    const actual = url.pathname.split("/");
    return expected.length === actual.length && expected.every((segment, index) =>
      /^\{[A-Za-z][A-Za-z0-9]*\}$/.test(segment) || segment === actual[index]);
  });
  if (method !== "GET" && method !== "HEAD" && !(method === "POST" && route?.readOnly === true)) {
    return jsonResponse({
      type: "about:blank",
      title: "Method not allowed",
      status: 405,
      detail: "Only configured read routes and the read-only analysis operation are supported."
    }, 405, { Allow: "GET, HEAD, POST, OPTIONS" });
  }
  if (!route) {
    return jsonResponse({
      type: "about:blank",
      title: "Static test route not found",
      status: 404,
      detail: "This route has no fixture in the current test release."
    }, 404);
  }

  const fixtureUrl = new URL(`/fixtures/${route.fixture}`, url);
  const fixtureResponse = await env.ASSETS.fetch(fixtureUrl);
  if (!fixtureResponse.ok) {
    return jsonResponse({
      type: "about:blank",
      title: "Fixture unavailable",
      status: 503
    }, 503);
  }

  const headers = new Headers(fixtureResponse.headers);
  for (const [name, value] of Object.entries(corsHeaders())) headers.set(name, value);
  headers.set("Content-Type", route.contentType ?? "application/json; charset=utf-8");
  let body = method === "HEAD" ? null : fixtureResponse.body;
  if (body && route.path.includes("{")) {
    let text = await fixtureResponse.text();
    const template = route.path.split("/");
    const actual = url.pathname.split("/");
    for (let index = 0; index < template.length; index++) {
      const match = /^\{([A-Za-z][A-Za-z0-9]*)\}$/.exec(template[index]);
      if (match) text = text.replaceAll(`"${match[1]}":""`, `"${match[1]}":${JSON.stringify(decodeURIComponent(actual[index]))}`);
    }
    body = text;
  }
  return new Response(body, {
    status: 200,
    headers
  });
}
