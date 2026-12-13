import React,{useEffect,useState,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {createClient} from '@supabase/supabase-js'
import {rememberStorage} from '../../assets/auth_login/remember-storage.js'
import {summary,today,unlock} from './home.js'
import './style.css'

const config=__PUBLIC__
let local
try{local=localStorage}catch{}
const storage=rememberStorage(local,'solem.auth.'+new URL(config.url).hostname+'.v1')
const client=createClient(config.url,config.publicKey,{auth:{storage,storageKey:storage.key,
    persistSession:true,autoRefreshToken:true,detectSessionInUrl:false,flowType:'pkce'}})
const classic='https://monitoramento-dados.streamlit.app/'
function Brand(){return <div className="brand"><span aria-hidden="true">✳</span> solem</div>}
function Landscape(){return <svg className="sky" viewBox="0 0 520 520" aria-hidden="true" preserveAspectRatio="xMidYMax slice">
  <defs>
    <linearGradient id="sun" x2="0" y2="1"><stop stopColor="#fff2cc"/><stop offset="1" stopColor="#ff925a"/></linearGradient>
    <radialGradient id="glow"><stop stopColor="#f89763" stopOpacity=".5"/><stop offset="1" stopColor="#ffc079" stopOpacity="0"/></radialGradient>
    <linearGradient id="hill" x2=".4" y2="1"><stop stopColor="#458bb1"/><stop offset="1" stopColor="#16334e"/></linearGradient>
  </defs>
  <circle cx="320" cy="300" r="250" fill="url(#glow)"/>
  {[104,142,182,229,282].map(r=><circle key={r} cx="320" cy="300" r={r} fill="none" stroke="#fff" strokeOpacity=".1"/>)}
  <circle cx="320" cy="300" r="74" fill="url(#sun)"/>
  <path fill="url(#hill)" d="M0 330 83 300 137 310 210 272 241 288 256 286 342 337 430 293 520 319V520H0Z"/>
  <path fill="#193d5b" d="M0 303 96 344 120 333 202 368 300 339 370 351 436 319 520 264V520H0Z"/>
  <path fill="#102942" d="M0 333 Q120 371 195 418 L270 422 411 366 520 346V520H0Z"/>
  <path fill="#0b1e34" d="M0 394 142 446 248 450 405 411 520 374V520H0Z"/>
  <path fill="none" stroke="#8bdcf5" strokeOpacity=".55" strokeWidth="2" d="M77 520Q368 464 235 443T255 398T300 383"/>
  <circle cx="301" cy="383" r="5" fill="#c9f2ff"/>
</svg>}
function Login(){
  const [signup,setSignup]=useState(false),[busy,setBusy]=useState(false),[note,setNote]=useState('')
  const form=useRef()
  async function submit(e){
    e.preventDefault()
    const values=new FormData(e.currentTarget), email=values.get('email').trim()
    storage.choose(values.has('remember'),email)
    setBusy(true);setNote('')
    try{
      const credentials={email,password:values.get('password')}
      const {data,error}=await (signup?client.auth.signUp(credentials):client.auth.signInWithPassword(credentials))
      if(error)throw error
      if(!data.session)setNote('Confira seu e-mail para confirmar a conta. Depois, volte aqui para entrar.')
      if(form.current)form.current.elements.password.value=''
    }catch{setNote('Confira o e-mail, a senha e a confirmação da conta. Tente novamente.')}
    finally{setBusy(false)}
  }
  return <main className="login">
    <aside><Landscape/><Brand/><h1>Corpo e mente.<br/>No seu ritmo.</h1></aside>
    <section><div className="mobile"><Brand/></div>
      <h2>{signup?'Crie sua conta':'Entrar no Solem'}</h2>
      <p>{signup?'Comece a acompanhar sua rotina.':'Acesse seus treinos, estudos e diário.'}</p>
      <form ref={form} onSubmit={submit}>
        <label>E-mail<input required type="email" name="email" maxLength="254" autoComplete="username" defaultValue={storage.email} placeholder="seu@email.com"/></label>
        <label>Senha<input required name="password" maxLength="256" type="password" autoComplete={signup?'new-password':'current-password'} placeholder="Sua senha"/></label>
        <label className="remember"><input type="checkbox" name="remember" defaultChecked={storage.remembered}/> Manter meu acesso neste dispositivo</label>
        {note&&<p role="status">{note}</p>}
        <button disabled={busy} className="primary">{busy?'Conectando…':signup?'Criar conta':'Entrar'} <span aria-hidden="true">→</span></button>
      </form>
      <button className="link" onClick={()=>{setSignup(!signup);setNote('')}}>{signup?'Já tenho uma conta':'Criar uma conta'}</button>
      {storage.email&&<button className="link" onClick={()=>{storage.forgetAll();location.reload()}}>Esquecer e-mail</button>}
    </section>
  </main>
}
async function logout(){
  try{await client.auth.signOut({scope:'local'})}finally{storage.forgetSession();location.reload()}
}
function Workspace({session,retry}){
  const frame=useRef(), latest=useRef(session), mounted=useRef(false)
  latest.current=session
  const [error,setError]=useState(''),[ready,setReady]=useState(false),[status,setStatus]=useState('Abrindo seu espaço…')
  const [diary,setDiary]=useState(null),[init,setInit]=useState(false)
  useEffect(()=>{
    const listen=event=>{
      if(event.origin!==location.origin)return
      if(event.data?.type==='solem-logout' && event.source===frame.current?.contentDocument?.querySelector('iframe[src*="/components/logout/"]')?.contentWindow){logout();return}
      if(event.source!==frame.current?.contentWindow)return
      switch(event.data?.type){
        case 'init':setInit(true);break
        case 'loaded':setStatus('Sincronizando seu histórico…');break
        case 'ready':setReady(true);break
        case 'failed':setError('Não foi possível iniciar os módulos no navegador. Tente novamente ou abra a versão anterior.');break
        case 'progress':setStatus('Preparando os módulos no navegador…');break
      }
    }
    window.addEventListener('message',listen)
    const timeout=setTimeout(()=>setError(previous=>previous||'O carregamento está demorando. Confira a conexão e tente novamente.'),120000)
    return ()=>{window.removeEventListener('message',listen);clearTimeout(timeout)}
  },[])
  const send=async identity=>{
    const personal=identity.library?await unlock(identity.library):null
    if(!frame.current || latest.current.user.id!==identity.user.id)return
    frame.current.contentWindow.postMessage({access:{...config,user:identity.user,owner:identity.owner,token:latest.current.access_token},personal},location.origin,personal?[personal]:[])
    mounted.current=true
  }
  useEffect(()=>{
    if(!init)return
    let alive=true
    let failure='Seu acesso foi recebido, mas não conseguimos validar a sessão. Tente novamente.'
    const load=async()=>{
      const res=await fetch('/api/session',{headers:{Authorization:'Bearer '+session.access_token},cache:'no-store'})
      if (res.status===401)failure='Sua sessão expirou. Clique em Sair e entre novamente.'
      if (res.status===403)failure='Confira a confirmação do seu e-mail antes de entrar.'
      if (!res.ok)throw Error()
      const identity=await res.json()
      if(identity.user.id!==session.user.id)throw Error()
      if(!alive)return
      if(mounted.current){
        frame.current.contentWindow.postMessage({access:{...config,user:identity.user,owner:identity.owner,token:session.access_token}},location.origin)
        return
      }
      client.from('solem_health_entries').select('kind,details').eq('day',today()).then(({data,error})=>{
        if(alive&&!error&&data)setDiary(summary(data))
      })
      failure='Não foi possível carregar a biblioteca pessoal. Tente novamente. Seus registros continuam no Supabase.'
      await send(identity)
    }
    load().catch(()=>{if(alive)setError(failure)})
    return ()=>{alive=false}
  },[init,session.access_token])
  const fmt=n=>n==null?'—':n.toLocaleString('pt-BR',{maximumFractionDigits:1})
  return <>
    <iframe ref={frame} title="Solem" allow="microphone; geolocation; fullscreen; clipboard-write; autoplay" className={ready?'app':'app hidden'} src="/work" />
    {!ready&&<main className="waiting"><header><Brand/><button className="link" onClick={logout}>Sair</button></header>
      <p className="date">{new Date().toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo',weekday:'long',day:'numeric',month:'long'})}</p>
      <h2>Seu dia</h2>
      {diary&&<><div className="metrics">{[['Água',diary.water,'ml'],['Refeições',diary.meals,''],['Calorias',diary.calories,'kcal'],['Proteína',diary.protein,'g']].map(([label,n,unit])=><div key={label}>{label}<strong>{fmt(n)} <small>{unit}</small></strong></div>)}</div>
      {diary.partial&&<p>Valores parciais. Há alimentos sem cálculo.</p>}</>}
      {error?<div role="alert"><p>{error}</p><button onClick={retry} className="primary">Tentar novamente</button> <a href={classic}>Abrir o site anterior</a></div>:
      <div role="status"><progress aria-label="Carregando módulos"/><p>{status}</p></div>}
    </main>}
  </>
}
function App(){
  const [session,setSession]=useState()
  const [attempt,setAttempt]=useState(0)
  useEffect(()=>{
    if(__LOCAL_TEST__){
      setSession({access_token:'local-only',user:{id:'demo'}})
      return
    }
    const {data}=client.auth.onAuthStateChange((_,s)=>setSession(s))
    return ()=>data.subscription.unsubscribe()
  },[])
  if(session===undefined)return <main className="waiting"><Brand/><p>Verificando seu acesso…</p></main>
  return session?<Workspace session={session} retry={()=>setAttempt(n=>n+1)} key={session.user.id+'-'+attempt}/>:<Login/>
}
createRoot(document.getElementById('root')).render(<App/>)
