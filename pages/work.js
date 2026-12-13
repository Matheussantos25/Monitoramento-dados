import {mount} from '/lib/stlite.js'

function start(access,archives){
  const runtime=mount({
    entrypoint:'start.py',files:{'access.json':JSON.stringify({...access,origin:location.origin})},
    archives,requirements:['plotly','tzdata','pillow','pandas'],sharedWorker:false,
    disableProgressToasts:true,disableModuleAutoLoadToasts:true,
    streamlitConfig:{'theme.base':'dark','theme.primaryColor':'#83DCFF','theme.backgroundColor':'#090F1B','theme.secondaryBackgroundColor':'#1B2940','theme.textColor':'#EEF6FF','client.toolbarMode':'minimal','client.showErrorDetails':'none'}
  },document.getElementById('root'))
  runtime._kernel.addEventListener('loadError',()=>notify('failed'))
  runtime._kernel.addEventListener('loadProgress',e=>notify('progress', String(e.detail)))
  runtime._kernel.addEventListener('loadFinished',()=>notify('loaded'))
  return runtime
}
const notify=(type,message)=>parent.postMessage({type,message},location.origin)
if (window!==parent){
  let runtime,starting=false,latest,loaded=false
  async function sync(){
    if (loaded && runtime) await runtime.writeFile('access.json',JSON.stringify({...latest,origin:location.origin}))
  }
  const observer=new MutationObserver(()=>{
    if(document.querySelector('[data-testid="stException"]')){notify('failed');observer.disconnect()}
    else if(document.querySelector('.st-key-solem_page,.st-key-mobile_navigation,[data-testid="stAlert"]')){
      notify('ready');observer.disconnect()
    }
  })
  observer.observe(document.getElementById('root'),{childList:true,subtree:true})
  addEventListener('message',async e=>{
    if(e.origin!==location.origin || e.source!==parent || !e.data?.access) return
    const {access,personal}=e.data
    if(latest && latest.user.id!==access.user.id) return
    latest=access
    try{
      if (starting) return await sync()
      starting=true
      const archives=[{url:'/solem.zip',format:'zip'}]
      if (personal) archives.push({buffer:personal,format:'zip'})
      runtime=start(access,archives)
      runtime._kernel.addEventListener('loadFinished',()=>{loaded=true;if(latest!==access)sync().catch(()=>notify('failed'))})
    }catch{notify('failed')}
  })
  notify('init')
}
