// Bundled ONLY into Pages advanced mode _worker.js. No privileged Supabase key.
const headers = {'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}
const fail = status=>new Response(null,{status,headers})
export function allowedLookup(target){
  if (!target || target.length > 3000) return false
  try {
    const u=new URL(target)
    if (u.protocol!=='https:'||u.username||u.password||u.port||u.hash) return false
    if (u.hostname==='freedictionaryapi.com')
      return /^\/api\/v1\/entries\/en\/[^/]+$/.test(u.pathname) && !u.search
    if (u.hostname==='commons.wikimedia.org')
      return u.pathname==='/w/api.php' && u.searchParams.get('action')==='query' && u.searchParams.get('format')==='json' && !u.searchParams.has('callback')
    return ['upload.wikimedia.org','thumb.wikimedia.org'].includes(u.hostname) && u.pathname.startsWith('/wikipedia/')
  } catch {return false}
}

export async function api(request, config, send=fetch) {
  const {pathname,searchParams}=new URL(request.url)
  if (request.method!=='GET') return fail(405)
  const authorization=request.headers.get('Authorization')
  if (!authorization?.startsWith('Bearer ')) return fail(401)
  try {
    const identity=await send(config.url+'/auth/v1/user',{
      // In this Pages runtime redirect 'error' rejects before contacting Supabase.
      // Never forward authorization to a redirect destination.
      headers:{apikey:config.publicKey,authorization},redirect:'manual',cache:'no-store'
    })
    if (!identity.ok) return fail([400,401,403].includes(identity.status)?401:503)
    const {id,email,created_at,email_confirmed_at}=await identity.json()
    if (!id || !email || !email_confirmed_at) return fail(403)
    if (pathname==='/api/session'){
      const owner=email.trim().toLowerCase()===config.owner
      return Response.json({user:{id,email,created_at},owner,library:owner?config.library:null},{headers})
    }
    if (pathname!=='/api/lookup') return fail(404)
    const target=searchParams.get('target')
    if (!allowedLookup(target)) return fail(400)
    const r=await send(target,{headers:{'User-Agent':'Solem/1.0 (https://github.com/Matheussantos25/Monitoramento-dados)'},redirect:'manual'})
    const mime=r.headers.get('Content-Type')?.split(';')[0]
    if (!r.ok || !['application/json','image/png','image/jpeg'].includes(mime)) return fail(502)
    if (+r.headers.get('Content-Length')>4_000_000) return fail(413)
    const parts=[]
    let n=0
    for await(const part of r.body){
      if ((n+=part.byteLength)>4_000_000) return fail(413)
      parts.push(part)
    }
    return new Response(new Blob(parts),{headers:{...headers,'Content-Type':mime}})
  } catch {return fail(503)}
}
