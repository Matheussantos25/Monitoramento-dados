import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'
import {randomBytes, createCipheriv, createHash} from 'node:crypto'
import {build} from 'vite'
import {execFileSync} from 'node:child_process'
const demo=process.argv.includes('--demo')
const python=process.env.PYTHON || 'python'
execFileSync(python,['pack/package_app.py',...(demo?['--demo']:[])])
const dist=demo?'.local/demo':'dist'
const base=path.dirname(fileURLToPath(import.meta.url))
if(path.resolve('.')!==base || path.resolve(dist)!==path.join(base,dist) ||
   fs.existsSync(dist) && fs.realpathSync(dist)!==path.resolve(dist)) throw Error('Unexpected output directory')
if(!demo) fs.rmSync(dist,{recursive:true,force:true})
fs.mkdirSync(dist,{recursive:true})
const copy=(src,where=src)=>fs.cpSync(src,dist+'/'+where,{recursive:true,filter:f=>!f.endsWith('.map')&&!f.endsWith('.ts')&&!f.endsWith('.test.js')})
copy('node_modules/@stlite/browser/build','lib')
for(const name of ['exercise_guide','workout_timer','food_order','gps_tracker','journal_calendar','note_editor','note_library','teleprompter']){
  copy('../assets/'+name, 'components/'+name)
}
copy('components')
for(const f of ['transformers.min.js','ort-wasm-simd-threaded.jsep.mjs','ort-wasm-simd-threaded.jsep.wasm'])
  copy('node_modules/@huggingface/transformers/dist/'+f,'voice-model/'+f)
copy('work.html')
copy('work.js')
copy('.local/solem.zip','solem.zip')
copy('../assets/solem-icon.png','solem.png')
if(demo) {
  fs.appendFileSync(dist+'/work.js','\n'+fs.readFileSync('tests/mock.js'))
  const mock={url:'http://127.0.0.1:8529',publicKey:'demo'}
  await build({define:{__PUBLIC__:JSON.stringify(mock),__LOCAL_TEST__:'true'},build:{outDir:dist,emptyOutDir:false}})
} else {
  // Only the Android client's public credentials are allowed. Never embed .env or secrets files.
  const local='../android-app/local.properties'
  const defaults=fs.existsSync(local)?Object.fromEntries(fs.readFileSync(local,'utf8').split(/\r?\n/)
    .filter(s=>/^SUPABASE_(PUBLISHABLE_KEY|URL)=/.test(s)).map(s=>[s.split('=')[0],s.slice(s.indexOf('=')+1).trim()])):{}
  const url=process.env.SUPABASE_URL||defaults.SUPABASE_URL
  const publicKey=process.env.SUPABASE_PUBLISHABLE_KEY||defaults.SUPABASE_PUBLISHABLE_KEY
  if (!/^https:\/\/[a-z0-9]+\.supabase\.co$/.test(url)) throw Error('Missing Supabase project URL')
  if (!publicKey?.startsWith('sb_publishable_')){
    const payload=JSON.parse(Buffer.from(publicKey.split('.')[1],'base64url'))
    if(payload.role!=='anon'||url!=='https://'+payload.ref+'.supabase.co') throw Error('Expected a public client key from this project')
  }
  const key=randomBytes(32), iv=randomBytes(12)
  const cipher=createCipheriv('aes-256-gcm',key,iv)
  const sealed=Buffer.concat([iv,cipher.update(fs.readFileSync('.local/personal.zip')),cipher.final(),cipher.getAuthTag()])
  const name='library-'+createHash('sha256').update(sealed).digest('hex').slice(0,16)+'.bin'
  fs.writeFileSync(dist+'/'+name,sealed)
  const owner=JSON.parse(fs.readFileSync('../account_defaults.json')).preserved_email
  const config={url,publicKey,owner,library:{name,key:key.toString('base64')}}
  // Advanced mode. Pages executes this module server-side, only on /api/*.
  fs.writeFileSync(dist+'/_worker.js',fs.readFileSync('worker.mjs','utf8').replaceAll('export ','')+
    '\nconst config='+JSON.stringify(config)+'\nexport default {fetch(request){return api(request,config)}}')
  fs.writeFileSync(dist+'/_routes.json',JSON.stringify({version:1,include:['/api/*'],exclude:[]}))
  fs.writeFileSync(dist+'/_headers',`/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: same-origin
  Content-Security-Policy: frame-ancestors 'self'; base-uri 'self'; object-src 'none'
  X-Frame-Options: SAMEORIGIN
  Cache-Control: no-cache
/lib/*
  Cache-Control: public, max-age=86400
/assets/*
  Cache-Control: public, max-age=31536000, immutable
/voice-model/*
  Cache-Control: public, max-age=86400
`)
  await build({define:{__PUBLIC__:JSON.stringify({url,publicKey}),__LOCAL_TEST__:'false'},build:{outDir:dist,emptyOutDir:false}})
}
const files=fs.readdirSync(dist,{recursive:true}).map(f=>fs.statSync(dist+'/'+f)).filter(f=>f.isFile())
const sizes=files.map(f=>f.size)
if(files.length>20000||Math.max(...sizes)>25*1024*1024) throw Error('Cloudflare Free limit exceeded')
console.log({files:files.length,bytes:sizes.reduce((a,b)=>a+b,0),largest:Math.max(...sizes)})
