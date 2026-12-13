const speak=document.querySelector('#speak'), stop=document.querySelector('#stop'), status=document.querySelector('#status')
const send=(type,value={})=>parent.postMessage({isStreamlitMessage:true,type:'streamlit:'+type,...value},location.origin)
const resize=()=>send('setFrameHeight',{height:document.body.scrollHeight+8})
new ResizeObserver(resize).observe(document.body)
window.addEventListener('message',e=>{if(e.source===parent && e.data?.type==='streamlit:render')resize()})
send('componentReady',{apiVersion:1})
let recorder,stream,clock,model
function release(){clearTimeout(clock);stream?.getTracks().forEach(t=>t.stop());stop.disabled=true}
stop.onclick=()=>{if(recorder?.state==='recording')recorder.stop()}
speak.onclick=async()=>{
  speak.disabled=true
  try{
    stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1}})
    recorder=new MediaRecorder(stream)
    const chunks=[]
    recorder.ondataavailable=e=>chunks.push(e.data)
    recorder.onstop=async()=>{
      release()
      let ctx
      try {
        status.textContent='Transcrevendo neste dispositivo…'
        ctx=new AudioContext({sampleRate:16000})
        const decoded=await ctx.decodeAudioData(await new Blob(chunks).arrayBuffer())
        const {pipeline,env}=await import('/voice-model/transformers.min.js')
        env.allowLocalModels=false
        env.backends.onnx.wasm.numThreads=1
        env.backends.onnx.wasm.wasmPaths=location.origin+'/voice-model/'
        model??=await pipeline('automatic-speech-recognition','onnx-community/whisper-tiny',{dtype:'q8',device:'wasm'})
        const {text}=await model(decoded.getChannelData(0),{language:'portuguese',task:'transcribe',chunk_length_s:25,stride_length_s:4})
        if(!text.trim())throw Error()
        send('setComponentValue',{dataType:'json',value:{id:crypto.randomUUID(),text:text.trim().slice(0,2000)}})
        status.textContent='Confira o texto abaixo antes de preencher.'
      }catch{status.textContent='Não consegui transcrever. Confira a conexão, tente novamente ou digite a frase.'}
      finally{if(ctx)ctx.close();speak.disabled=false}
    }
    recorder.start()
    stop.disabled=false
    status.textContent='Ouvindo… toque em Concluir fala ao terminar.'
    clock=setTimeout(()=>stop.click(),60000)
  }catch{release();speak.disabled=false;status.textContent='Confira a permissão do microfone ou digite a frase abaixo.'}
}
window.addEventListener('pagehide',release)
