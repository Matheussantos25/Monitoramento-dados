import test from 'node:test'
import assert from 'node:assert/strict'
import {api,allowedLookup} from '../worker.mjs'
import {summary,today,unlock} from '../src/home.js'
import fs from 'node:fs'
import {unzipSync} from 'fflate'

const config={url:'https://test.supabase.co',owner:'one@example.test',publicKey:'public',library:{key:'for-owner'}}
const signed=new Request('https://solem.example/api/session',{headers:{Authorization:'Bearer demo'}})
const user=(email,confirmed=true)=>async (url,opts)=>{
  assert.equal(url,config.url+'/auth/v1/user')
  assert.equal(opts.headers.authorization,'Bearer demo')
  assert.equal(opts.redirect,'manual')
  return Response.json({id:'someone',email,created_at:'2020-01-01',email_confirmed_at:confirmed?'2020-01-01':null})
}
test('closed without verification or a confirmed email',async()=>{
  assert.equal((await api(new Request(signed.url),config)).status,401)
  assert.equal((await api(signed,config,user(config.owner,false))).status,403)
  assert.equal((await api(signed,config,async()=>new Response(null,{status:401}))).status,401)
})
test('Pages rejects upstream redirects without forwarding session or lookup',async()=>{
  const redirect=()=>Response.redirect('https://example.test/other')
  const response=await api(signed,config,async(_,opts)=>{
    assert.equal(opts.redirect,'manual')
    return redirect()
  })
  assert.equal(response.status,503)
  const query=new Request('https://solem.example/api/lookup?target=https://freedictionaryapi.com/api/v1/entries/en/test',{headers:signed.headers})
  let requests=0
  const lookup=await api(query,config,async(url,opts)=>{
    if (++requests===1) return user(config.owner)(url,opts)
    assert.equal(opts.redirect,'manual')
    assert.equal(opts.headers.authorization,undefined)
    return redirect()
  })
  assert.equal(lookup.status,502)
  assert.equal(requests,2)
})
test('only the verified legacy user receives the protected library',async()=>{
  const owner=await api(signed,config,user(config.owner))
  assert.match(owner.headers.get('cache-control'),/no-store/)
  assert.deepEqual((await owner.json()).library,config.library)
  const fresh=await (await api(signed,config,user('new@example.test'))).json()
  assert.equal(fresh.library,null)
  assert.equal(fresh.owner,false)
})
test('lookup is restricted to dictionary and public Wikimedia content',()=>{
  assert.ok(allowedLookup('https://freedictionaryapi.com/api/v1/entries/en/notice'))
  assert.ok(allowedLookup('https://commons.wikimedia.org/w/api.php?action=query&format=json'))
  assert.ok(!allowedLookup('https://example.org/'))
  assert.ok(!allowedLookup('http://upload.wikimedia.org/wikipedia/test'))
})
test('summary skips unmeasured and skipped meals, São Paulo day',()=>{
  assert.equal(today(new Date('2026-12-13T02:00Z')),'2026-12-12')
  const nutrition={complete:true,items:[{food_id:'rice',grams:100}],totals:{kcal:130,protein_g:2.5}}
  assert.deepEqual(summary([{kind:'water',details:{volume_ml:200,quantidade:2}},{kind:'meal',details:{nutrition}},{kind:'meal',details:{sem_refeicao:true}},{kind:'meal',details:{}}]),{water:400,meals:2,calories:130,protein:2.5,partial:true})
})
test('production build includes all modules and no personal files in public archive',async()=>{
  const data=unzipSync(fs.readFileSync('dist/solem.zip'))
  for(const file of ['assets/ranks/rank_7.svg','assets/workout_timer/index.html','solem_training_cycle.py','solem_health_ui.py','solem_languages_ui.py','solem_notes_library.py','solem_vocabulary.py','solem_workspace_ui.py','voice_recorder.py'])assert.ok(data[file],file)
  const worker=fs.readFileSync('dist/_worker.js','utf8')
  const {library,owner}=JSON.parse(worker.match(/^const config=(.+)$/m)[1])
  for(const [name,file] of Object.entries(data)){
    assert.doesNotMatch(name,/secrets|\.env|demo_data|^prompts|^edits_motivacionais/)
    assert.equal(Buffer.from(file).includes(owner),false,name)
  }
  const original=global.fetch
  try {
    global.fetch=async()=>new Response(fs.readFileSync('dist/'+library.name))
    const files=unzipSync(new Uint8Array(await unlock(library)))
    assert.ok(files['edits_motivacionais/edit_solo.mp4'])
    assert.ok(files['prompts/gabarito.md'])
  }finally{global.fetch=original}
})
