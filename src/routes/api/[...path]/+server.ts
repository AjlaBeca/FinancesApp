import { env } from '$env/dynamic/private';
import type { RequestHandler } from './$types';

// Same-origin REST proxy for the production Node server. Vite uses its dev proxy.
const proxy: RequestHandler = async ({ request, url, params }) => {
  const backend = env.BACKEND_URL || 'http://127.0.0.1:8000';
  const target = new URL(`/api/${params.path}`, backend);
  target.search = url.search;
  const headers = new Headers();
  if (request.headers.has('content-type')) headers.set('content-type', request.headers.get('content-type')!);
  try {
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body: ['GET', 'HEAD'].includes(request.method) ? undefined : await request.arrayBuffer()
    });
    const responseHeaders = new Headers();
    for (const name of ['content-type', 'content-disposition']) {
      if (upstream.headers.has(name)) responseHeaders.set(name, upstream.headers.get(name)!);
    }
    responseHeaders.set('cache-control', 'no-store');
    return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: 'The household backend is unavailable. Start FastAPI and try again.' }, { status: 503 });
  }
};
export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
