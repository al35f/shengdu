'use strict';
const $=id=>document.getElementById(id);
const symbols={
 pause:'<circle cx="12" cy="12" r="9.5"/><path d="M10 9v6m4-6v6"/>',
 expand:'<path d="M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6"/>',
 mute:'<path d="M3 9v6h4l5 4V5L7 9ZM16 10l5 5m0-5-5 5"/>',
 help:'<circle cx="12" cy="12" r="9.5"/><path d="M9 9a3 3 0 1 1 4.7 2.5C12.5 12.3 12 12.6 12 14m0 3h.01"/>',
 info:'<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5m0-9h.01"/>',
 video:'<rect x="2" y="5" width="14" height="14" rx="3"/><path d="m16 10 5-3q1-.5 1 .5v9q0 1-1 .5l-5-3"/>',
 upload:'<path d="M12 3v12M7 8l5-5 5 5M3 14v4a3 3 0 0 0 3 3h12a3 3 0 0 0 3-3v-4"/>',
 circlePlay:'<circle cx="12" cy="12" r="9.5"/><path d="m10 8 6 4-6 4Z" fill="currentColor" stroke="none"/>',
 sliders:'<path d="M3 6h3m4 0h11M3 12h11m4 0h3M3 18h5m4 0h9"/><circle cx="8" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="10" cy="18" r="2"/>',
 shield:'<path d="m12 2 8.5 3.5v6c0 5.5-5.2 9.1-8.5 10.5-3.3-1.4-8.5-5-8.5-10.5v-6Z"/><path d="m8.5 12 2.3 2.4 4.8-5"/>',
 arrow:'<path d="M3 12h17m-6-6 6 6-6 6"/>',back:'<path d="M21 12H4m6-6-6 6 6 6"/>',
 down:'<path d="m6 9 6 6 6-6"/>',x:'<path d="M6 6l12 12M6 18 18 6"/>',
 volume:'<path d="M3 9v6h4l5 4V5L7 9ZM16 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"/>',
 stop:'<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
 spark:'<path d="M10 3Q11.2 11 19 12Q11.2 13 10 21Q8.9 13 1.5 12Q8.9 11 10 3ZM19 2v6m-3-3h6m-2 11v5m-2.5-2.5h5"/>',
 wave:'<path d="M3 10v4M7.5 6v12M12 3v18M16.5 7v10M21 10v4"/>',
 file:'<path d="M6 2h9l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM14 2v6h6M9 12l5 3-5 3Z"/>',
 plus:'<path d="M12 4v16M4 12h16"/>',check:'<path d="m4 12 5 5 11-11"/>',
 repeat:'<path d="M20 4v5h-5M4 20v-5h5M20 9a8.5 8.5 0 0 0-16 0m0 6a8.5 8.5 0 0 0 16 0"/>',
 history:'<path d="M3 4v5h5m-5 0a9 9 0 1 1 .7 8M12 7v5l3 2"/>',
 del:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15m-9 5v6m4-6v6"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M3 16v3a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3"/>',
 edit:'<path d="M14 5 19 10M4 15l12-12q2-2 4 0t0 4L9 18l-6 2Z"/>',
 cc:'<rect x="2" y="4" width="20" height="16" rx="3"/><path d="M6 12h3m4 0h5M6 16h6m4 0h2"/>'
};
const icon=k=>'<svg aria-hidden="true" class="ico" viewBox="0 0 24 24">'+symbols[k]+'</svg>';
document.querySelectorAll('[data-i]').forEach(i=>i.outerHTML=icon(i.dataset.i));
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const time=t=>[Math.floor(t/3600)||'',Math.floor(t/60)%60,Math.floor(t)%60].filter(v=>v!=='').map(x=>String(x).padStart(2,'0')).join(':');
const size=b=>b>=1048576?(b/1048576).toFixed(1)+' MB':Math.ceil(b/1024)+' KB';
const meta=j=>time(j.info.duration)+'　·　'+j.info.width+' × '+j.info.height+'　·　'+size(j.size);
const link=(j,kind)=>'/api/jobs/'+j.id+'/file/'+kind+'?v='+j.revision;
const busy=j=>['queued','working','canceling'].includes(j.status);
let voice='original',draft=null,sourceURL=null,up=null,token=0,player=new Audio(),poll,routeVersion=0,toastTimer;
let sampling={sampleStart:null,sampleLength:6};
const voices={original:['原视频音色','自动提取','#3467f5','#e7f0ff'],af_heart:['Heart','美式女声','#7851e9','#eee9ff'],am_michael:['Michael','美式男声','#2f77ee','#e2efff'],bf_emma:['Emma','英式女声','#d7528c','#ffe8f2'],bm_george:['George','英式男声','#148674','#dcf5f0']};
for(let i=0;i<13;i++){
  $('waves').innerHTML+='<path fill="none" stroke="#bad0ff" stroke-width=".9" opacity="'+(.6-i*.031)+'" d="M-30 '+(48+i*9)+' C245 '+(50+i*17)+' 315 '+(306-i*10)+' 637 226 M1630 '+(76+i*10)+' C1365 '+(59+i*17)+' 1260 '+(295-i*8)+' 988 230"/>';
}
function toast(text){clearTimeout(toastTimer);$('toast').textContent=text;$('toast').hidden=false;toastTimer=setTimeout(()=>$('toast').hidden=true,4000)}
async function api(url,method='GET',data){
 const resp=await fetch('/api/'+url,{method,headers:{'X-Shengdu':'1','Content-Type':'application/json'},body:data?JSON.stringify(data):undefined});
 const result=await resp.json();
 if(!resp.ok)throw new Error(typeof result.detail==='string'?result.detail:'请求未完成，请检查设置后重试。');
 return result;
}
function fail(e){toast(e.message==='Failed to fetch'?'无法连接本地服务，请重新启动声渡。':e.message)}
function modal(title,html){
 $('modalTitle').textContent=title;$('modalBody').innerHTML=html;$('modal').showModal();
}
$('close').onclick=()=>$('modal').close();
$('modal').onclick=e=>{if(e.target===$('modal')&&e.target.getBoundingClientRect().left>e.clientX)$('modal').close()};
$('help').onclick=()=>modal('使用帮助','<h3>如何生成英文视频？</h3><p>选择含普通话的视频，保留默认的「原视频音色」，点击「开始翻译」。系统会提取一段中文人声，用同一音色生成英文。每条视频使用一种音色，多人视频可点「选原声」手动指定说话人。处理时可进入历史记录，也可继续添加任务。</p><h3>画面里已有中文字幕怎么办？</h3><p>独立字幕轨会自动移除。已压进画面的文字请开启「遮盖原有字幕」，暂停预览并调整深色横条。英文字幕会显示在横条中间。该功能不会修复底图或翻译画面上其他文字。</p><h3>可以修改翻译吗？</h3><p>完成后点击「校对与重新配音」，逐句修改英文、切换音色并重新生成。加速明显的句子可以适当缩短。MP4、SRT 和纯配音 MP3 均可单独下载。</p><h3>文件保存在哪里？</h3><p>视频与结果保存在本机 LinguaVideo 的 data 文件夹。可从历史记录删除任务，删除不会影响原始文件或另存的成片。翻译时请保持本地服务运行。</p>');
let voiceReady=null,hasDemo=false;
$('voiceSetup').onclick=()=>modal('启用原视频音色','<p>在 ASMR-Dubber 中安装 IndexTTS2 模型，再将 ASMR-Dubber 的安装目录写入声渡根目录的 dubber.path 文件。重启声渡后将自动识别。具体步骤见 README。</p><p>未配置时可选择四种固定英文音色。</p>');
async function health(){
 let ok=false;
 try{
   const info=await api('status');ok=info.ready;
   hasDemo=info.demo;
   $('demo').hidden=!hasDemo||$('drop').hidden;
   $('voiceSetup').hidden=info.original;
   if(voiceReady!==info.original){
     voiceReady=info.original;
     if(!voiceReady&&voice==='original')changeVoice('af_heart');
     else changeVoice(voice);
     document.querySelector('.intro p').textContent=voiceReady?'提取原视频音色，自动生成英文配音和同步字幕':'上传中文视频，自动生成英文配音和同步字幕';
   }
 }catch{}
 $('server').classList.toggle('off',!ok);$('server').lastElementChild.textContent=ok?'本地运行中':'服务未就绪';
}
health();setInterval(health,30000);
function nameTag(k){
 const [n,t,c,b]=voices[k];
 return '<span class="voiceName"><span class="avatar" style="background:'+b+';color:'+c+'">'+icon('wave')+'</span><b>'+n+'</b><em>'+t+'</em></span>';
}
function menu(show){$('voiceMenu').hidden=!show;$('voiceBtn').setAttribute('aria-expanded',show)}
function changeVoice(k){
 voice=k;stopVoice();$('voiceLabel').innerHTML=nameTag(k);
 if(k==='original'&&sampling.sampleStart!=null)$('voiceLabel').querySelector('em').textContent=time(sampling.sampleStart)+' 起';
 $('flagEn').innerHTML=k[0]==='b'?'<rect width="24" height="24" fill="#274992"/><path d="m0 0 24 24M0 24 24 0" stroke="white" stroke-width="5"/><path d="m0 0 24 24M0 24 24 0" stroke="#e3414a" stroke-width="2"/><path d="M12 0v24M0 12h24" stroke="white" stroke-width="8"/><path d="M12 0v24M0 12h24" stroke="#e3414a" stroke-width="5"/>':'<rect width="24" height="24" fill="white"/><path stroke="#e94c59" stroke-width="2" d="M0 1h24M0 5h24M0 9h24M0 13h24M0 17h24M0 21h24M0 24h24"/><rect width="12" height="13" fill="#3654a5"/><path stroke="white" stroke-dasharray="1 2" d="M3 3h8M2 6h9M2 9h9"/>';
 $('voiceMenu').innerHTML=Object.keys(voices).map(v=>'<button role="option" aria-selected="'+(v===k)+'" data-key="'+v+'">'+nameTag(v)+(k===v?icon('check'):'')+'</button>').join('');
 $('voiceMenu').querySelectorAll('button').forEach(b=>b.onclick=()=>{
   menu(false);
   if(b.dataset.key==='original'&&voiceReady===false){$('voiceSetup').click();return}
   changeVoice(b.dataset.key);$('voiceBtn').focus()
 });
}
function sourceButton(k){return k==='original'?icon('wave')+'选原声':icon('volume')+'试听'}
function stopVoice(){player.pause();if($('compare'))$('compare').innerHTML=icon('circlePlay')+'听原声';$('listen').innerHTML=sourceButton(voice)}
$('listen').onclick=()=>{
 if(voice==='original'){
   $('preview').pause();stopVoice();
   selectSample(draft,sampling,$('preview').currentTime||0,s=>{sampling=s;changeVoice('original')});
   return;
 }
 if(!player.paused){stopVoice();return}
 $('preview').pause();player.src='/static/'+voice+'.wav';player.onended=stopVoice;
 player.play().then(()=>$('listen').innerHTML=icon('stop')+'停止').catch(()=>{stopVoice();toast('无法播放试听音频')});
};
$('voiceBtn').onclick=()=>menu($('voiceMenu').hidden);
document.addEventListener('click',e=>{if(!e.target.closest('.voices'))menu(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')menu(false)});
changeVoice(voice);
function options(){
 return {voice,...sampling,music:$('music').checked,mask:$('mask').checked,subtitles:$('subtitles').checked,position:+$('position').value,height:+$('height').value};
}
function adjust(){
 const h=+$('height').value;
 $('position').min=Math.ceil(h/2);$('position').max=Math.floor(100-h/2);
 const opt=options(),m=$('maskPreview'),wrap=$('previewWrap'),v=$('preview');
 $('posVal').textContent=opt.position+'%';$('htVal').textContent=h+'%';
 $('maskControls').hidden=!opt.mask;m.hidden=!opt.mask;
 if(!opt.mask||!draft)return;
 const aspect=v.videoWidth?v.videoWidth/v.videoHeight:draft.info.width/draft.info.height;
 const w=Math.min(wrap.clientWidth,wrap.clientHeight*aspect),vh=w/aspect;
 m.textContent=opt.subtitles?'English subtitles':'';
 Object.assign(m.style,{width:w+'px',height:vh*h/100+'px',top:(wrap.clientHeight-vh)/2+vh*(opt.position-h/2)/100+'px',left:(wrap.clientWidth-w)/2+'px',fontSize:Math.min(vh*.05,w*.05,vh*h*.004)+'px'});
}
['mask','height','position','subtitles'].forEach(id=>$(id).oninput=adjust);
new ResizeObserver(adjust).observe($('previewWrap'));
$('preview').onloadedmetadata=adjust;
const preview=$('preview');
$('playSrc').onclick=preview.onclick=()=>{if(preview.paused)preview.play().catch(()=>toast('预览暂不可用'));else preview.pause()};
preview.onplay=()=>{stopVoice();$('playSrc').innerHTML=icon('pause')};
preview.onpause=()=>{$('playSrc').innerHTML=icon('circlePlay')};
preview.ontimeupdate=()=>{
 $('now').textContent=time(preview.currentTime);
 if(preview.duration)$('scrub').value=preview.currentTime/preview.duration*1000;
};
$('scrub').oninput=()=>{if(isFinite(preview.duration))preview.currentTime=preview.duration*$('scrub').value/1000};
$('muteSrc').onclick=()=>{preview.muted=!preview.muted;$('muteSrc').innerHTML=icon(preview.muted?'mute':'volume')};
function view(state){
 for(const key of ['selected','loading','drop'])$(key).hidden=key!==state;
 $('reset').hidden=state!=='selected';$('demo').hidden=!hasDemo||state!=='drop';
 $('start').disabled=state==='loading';
}
function reset(dispose=true){
 sampling={sampleStart:null,sampleLength:6};changeVoice(voice);
 token++;if(up){up.abort();up=null}
 const v=$('preview');v.onerror=null;v.pause();v.removeAttribute('src');v.removeAttribute('poster');v.load();
 if(sourceURL)URL.revokeObjectURL(sourceURL);
 if(draft&&dispose)api('jobs/'+draft.id,'DELETE').catch(()=>{});
 draft=null;sourceURL=null;$('file').value='';view('drop');$('previewNote').hidden=true;
}
function importVideo(file){
 if(!file)return;
 if(!/\.(mp4|m4v|mov|mkv|webm|avi)$/i.test(file.name))return toast('请选择 MP4、MOV、MKV、WebM、AVI 或 M4V 视频');
 if(!file.size||file.size>2*1024**3)return toast('请选择非空且不超过 2 GB 的视频');
 reset();view('loading');
 const keep=token;
 $('loadLabel').textContent='正在导入视频';$('loaded').style.width='0';
 const x=up=new XMLHttpRequest();
 x.open('POST','/api/upload?name='+encodeURIComponent(file.name));
 x.setRequestHeader('X-Shengdu','1');x.setRequestHeader('Content-Type','application/octet-stream');
 x.responseType='json';
 x.upload.onprogress=e=>{if(e.lengthComputable){$('loaded').style.width=e.loaded/e.total*100+'%';if(e.loaded>=e.total)$('loadLabel').textContent='正在检查视频'}};
 x.onerror=()=>{reset();toast('导入失败，请检查本地服务')};
 x.onload=()=>{
   if(keep!==token)return;
   up=null;
   if(x.status!==200||!x.response){reset();toast(x.response?.detail||'读取视频失败');return}
   const j=draft=x.response;
   view('selected');
   $('now').textContent='00:00';$('total').textContent=time(j.info.duration);$('scrub').value=0;
   $('filename').textContent=j.name;$('metadata').textContent=meta(j);
   const v=$('preview'),notice=$('previewNote');v.poster=link(j,'cover');
   v.onerror=async()=>{
      v.onerror=null;notice.hidden=false;notice.textContent='正在准备浏览器预览…';
      try{
       await api('jobs/'+j.id+'/preview','POST');
       if(token===keep){v.src=link(j,'preview');notice.hidden=true}
      }catch{if(token===keep)notice.textContent='此格式暂不支持预览，仍可尝试翻译'}
   };
   v.src=sourceURL=URL.createObjectURL(file);adjust();
 };
 x.send(file);
}
$('drop').onclick=$('reset').onclick=()=>$('file').click();
$('drop').onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();$('file').click()}};
$('file').onchange=e=>importVideo(e.target.files[0]);
$('abort').onclick=$('remove').onclick=()=>reset();
for(const key of ['dragover','drop','dragleave'])$('drop').addEventListener(key,e=>{
 e.preventDefault();$('drop').classList.toggle('drag',key==='dragover');
 if(key==='drop')importVideo(e.dataTransfer.files[0]);
});
$('demo').onclick=async()=>{
 $('demo').disabled=true;
 try{const r=await fetch('/static/demo.mp4');if(!r.ok)throw Error();importVideo(new File([await r.blob()],'午后茶室 · 示例视频.mp4',{type:'video/mp4'}))}
 catch{toast('示例视频加载失败')}finally{$('demo').disabled=false}
};
$('start').onclick=async()=>{
 if(!draft){$('file').click();return}
 const j=draft;
 $('start').disabled=true;stopVoice();
 try{
   await api('jobs/'+j.id+'/start','POST',{options:options()});
   reset(false);location.hash='job/'+j.id;
 }catch(e){fail(e)}finally{$('start').disabled=false}
};

async function removeJob(j){
 modal('删除任务？','<p>将删除本机任务「'+esc(j.name)+'」和相关缓存、成片。原始视频和已下载的文件不受影响。</p><div class="dialogActions"><button class="outline" id="no">取消</button><button class="primary danger" id="yes">确认删除</button></div>');
 $('no').onclick=()=>$('modal').close();
 $('yes').onclick=async()=>{
   try{await api('jobs/'+j.id,'DELETE');$('modal').close();route();toast('任务已删除')}catch(e){fail(e)}
 };
}
function historyList(jobs){
 $('list').innerHTML=jobs.length?jobs.map(j=>'<div class="row"><a class="rowLink" href="#job/'+j.id+'"><img alt="" src="'+link(j,'cover')+'"><div class="rowName"><strong>'+esc(j.name)+'</strong><small>'+time(j.info.duration)+'　·　'+new Date(j.created*1000).toLocaleString('zh-CN',{hour12:false})+'</small></div><span class="status '+j.status+'">'+(busy(j)?j.progress+'%':esc(j.stage))+'</span></a><button class="iconButton" aria-label="删除任务" title="删除任务" '+(busy(j)?'disabled':'')+'>'+icon('del')+'</button></div>').join(''):'<div class="empty">'+icon('history')+'<h3>还没有翻译记录</h3><p>在工作台完成的翻译会保存在这里。</p><a class="primary" href="#home">去上传视频</a></div>';
 $('list').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>removeJob(jobs[i]));
}
$('back').onclick=()=>location.hash='home';
function progressPage(j){
 const i=j.progress<37?0:j.progress<53?1:j.progress<81?2:3;
 const clone=j.options.voice==='original';
 const steps=['识别与翻译',...(clone?['提取原声']:j.options.music?['分离背景音乐']:[]),clone?'原音色配音':'英文配音','合成视频'];
 const idx=i-(i>0&&!clone&&!j.options.music?1:0);
 const state=[j.progress,j.stage,j.note,j.status].join(':');
 if($('cancel')?.dataset.state===state)return;
 $('jobBody').innerHTML='<div class="panel progress"><img class="progArt" src="/static/translation.svg" alt=""><h2>'+esc(j.stage)+'<span>'+j.progress+'%</span></h2><p>'+esc(j.note||j.name)+'</p><div class="track"><div style="width:'+j.progress+'%"></div></div><div class="stages">'+steps.map((s,k)=>'<span class="'+(k<=idx?'passed':'')+'">'+(k<idx?icon('check'):'<b>'+(k+1)+'</b>')+s+'</span>').join('')+'</div><small>可前往历史记录查看进度。请保持本地服务运行。</small><button class="plain" id="cancel" '+(j.status==='canceling'?'disabled':'')+'>取消任务</button></div>';
 $('cancel').dataset.state=state;
 $('cancel').onclick=async()=>{try{$('cancel').disabled=true;await api('jobs/'+j.id+'/cancel','POST')}catch(e){fail(e)}};
}
async function redo(j,spec){
 try{
   await api('jobs/'+j.id+'/start','POST',spec);route();
 }catch(e){fail(e);if($('save'))$('save').disabled=false}
}
function errorPage(j){
 $('jobBody').innerHTML='<div class="panel empty">'+icon('info')+'<h3>'+esc(j.stage)+'</h3><p>'+esc(j.error||j.name)+'</p><div class="downloads"><button class="outline" id="return">'+(j.revision?'查看上次成片':'换个视频')+'</button><button id="retry" class="primary">'+icon('repeat')+'重试</button></div></div>';
 $('retry').onclick=()=>redo(j,{options:j.options});
 if(j.options.voice==='original'){
    $('retry').insertAdjacentHTML('beforebegin','<button id="pickAgain" class="outline">选原声</button>');
    $('pickAgain').onclick=()=>selectSample(j,j.options,0,s=>redo(j,{options:{...j.options,...s}}),true);
 }
 $('return').onclick=()=>{if(j.revision)resultPage(j);else location.hash='home'};
}
function resultPage(j){
 const opts={...(j.used||j.options)};
 const changes=j.rows.map((r,i)=>'<div class="line"><button class="seek" data-start="'+r.start+'" title="跳转到此句">'+icon('circlePlay')+time(r.start)+' – '+time(r.end)+'</button>'+(r.fast?'<small class="warn">语速偏快，可缩短句子</small>':'')+'<textarea aria-label="第 '+(i+1)+' 句英文" spellcheck="true" lang="en" rows="2">'+esc(r.text)+'</textarea></div>').join('');
 const file=(type,label,ic)=>'<a class="'+(type==='mp4'?'primary':'outline')+'" href="'+link(j,type)+'&download=1" download>'+icon(ic)+label+'</a>';
 $('jobBody').innerHTML='<div class="grid result"><div class="panel output"><div class="panelHead"><h2><span class="tick">'+icon('check')+'</span>翻译完成</h2><span class="resultTitle" title="'+esc(j.name)+'">'+esc(j.name)+'</span></div><div class="viewer"><video playsinline controls id="movie" preload="metadata" src="'+link(j,'mp4')+'#t=0.01"></video></div><div class="spec"><small>'+meta(j).split('　·　').slice(0,2).join('　·　')+'</small><small>'+(opts.voice==='original'?'原视频音色':voices[opts.voice][1])+' · '+(opts.subtitles?'已添加英文字幕':'字幕单独下载')+'</small></div><div class="downloads">'+file('mp4','下载视频 MP4','download')+file('srt','字幕 SRT','cc')+file('mp3','配音 MP3','wave')+'</div></div>'+
 '<div class="panel editor"><h2>'+icon('edit')+'校对与重新配音</h2><div class="editorVoice"><select id="editVoice" aria-label="切换配音">'+Object.keys(voices).map(k=>'<option value="'+k+'" '+(opts.voice===k?'selected':'')+'>'+(k==='original'?'原视频音色':voices[k].slice(0,2).join(' · '))+'</option>').join('')+'</select><button class="listen" id="tryVoice">'+icon('volume')+'试听</button></div><div class="lines">'+changes+'</div><div class="editorOptions"><label><input type="checkbox" id="reSub" '+(opts.subtitles?'checked':'')+'>英文字幕</label><label><input type="checkbox" id="reMusic" '+(opts.music?'checked':'')+'>背景音乐</label></div><button class="primary" id="save">'+icon('repeat')+'重新生成</button><small>生成成功后替换上次成片，可先下载保存。</small></div></div>';
 const movie=$('movie'),lines=Array.from(document.querySelectorAll('.line'));
 if(voiceReady===false&&opts.voice!=='original')$('editVoice').querySelector('[value=original]').disabled=true;
 movie.controls=false;
 movie.parentElement.insertAdjacentHTML('afterend','<div class="transport"><button class="plain" aria-label="播放或暂停成片" id="playOut">'+icon('circlePlay')+'</button><span id="at">00:00</span><input type="range" min="0" max="1000" value="0" aria-label="成片进度" id="timeline"><span>'+time(j.info.duration)+'</span><button class="plain" id="soundOut" aria-label="切换成片静音">'+icon('volume')+'</button><button class="plain" id="expand" aria-label="全屏播放">'+icon('expand')+'</button></div>');
 $('playOut').onclick=movie.onclick=()=>{if(movie.paused)movie.play().catch(fail);else movie.pause()};
 $('soundOut').onclick=()=>{movie.muted=!movie.muted;$('soundOut').innerHTML=icon(movie.muted?'mute':'volume')};
 $('timeline').oninput=()=>{movie.currentTime=$('timeline').value*j.info.duration/1000};
 $('expand').onclick=()=>{if(movie.requestFullscreen)movie.requestFullscreen().catch(fail);else if(movie.webkitEnterFullscreen)movie.webkitEnterFullscreen()};
 movie.onfullscreenchange=()=>{movie.controls=document.fullscreenElement===movie};
 movie.addEventListener('play',()=>{if($('movie')===movie)$('playOut').innerHTML=icon('pause')});
 movie.addEventListener('pause',()=>{if($('movie')===movie)$('playOut').innerHTML=icon('circlePlay')});
 movie.addEventListener('timeupdate',()=>{if($('movie')===movie){$('at').textContent=time(movie.currentTime);$('timeline').value=movie.currentTime/j.info.duration*1000}});
 lines.forEach(l=>l.querySelector('button').onclick=()=>{movie.currentTime=Number(l.querySelector('button').dataset.start);movie.play().catch(fail)});
 movie.ontimeupdate=()=>lines.forEach((l,i)=>l.classList.toggle('current',movie.currentTime>=j.rows[i].start&&movie.currentTime<j.rows[i].end));
 const listen=$('tryVoice');
 function stop(){stopVoice();listen.innerHTML=sourceButton($('editVoice').value)}
 const r=j.reference;
 if(r){
   document.querySelector('.output .downloads').insertAdjacentHTML('beforebegin','<div class="referenceLine"><span>中文参考原声 · '+time(r.start)+' – '+time(r.end)+'</span><button id="compare" class="textButton">'+icon('circlePlay')+'听原声</button></div>');
   $('compare').onclick=()=>{
      if(!player.paused){stop();return}
      movie.pause();player.src=link(j,'reference');player.onended=stop;
      player.play().then(()=>$('compare').innerHTML=icon('stop')+'停止').catch(fail);
   };
 }
 function updateVoice(){stop();listen.title=$('editVoice').value==='original'?'自动提取或指定原视频中的单人片段':'试听英文音色'}
 movie.onplay=stop;$('editVoice').onchange=updateVoice;updateVoice();
 listen.onclick=()=>{
   if($('editVoice').value==='original'){
      movie.pause();stop();
      selectSample(j,opts,movie.currentTime,s=>{Object.assign(opts,s);toast('取样设置已更新，点击「重新生成」后生效')});
      return;
   }
   if(!player.paused){stop();return}
   movie.pause();player.src='/static/'+$('editVoice').value+'.wav';player.onended=stop;
   player.play().then(()=>listen.innerHTML=icon('stop')+'停止').catch(stop);
 };
 $('save').onclick=()=>{
   const texts=lines.map(l=>l.querySelector('textarea').value.trim());
   const bad=texts.findIndex(t=>!/[A-Za-z0-9]/.test(t));
   if(bad!==-1){lines[bad].querySelector('textarea').focus();toast('请填写第 '+(bad+1)+' 句英文');return}
   $('save').disabled=true;
   movie.pause();stop();
   redo(j,{texts,options:{...opts,voice:$('editVoice').value,subtitles:$('reSub').checked,music:$('reMusic').checked}});
 };
}
async function route(){
 const ver=++routeVersion;
 clearTimeout(poll);stopVoice();$('preview').pause();
 if($('movie')){$('movie').pause();$('movie').removeAttribute('src');$('movie').load()}
 $('jobBody').replaceChildren();
 const key=location.hash.match(/^#job\/([0-9a-f]{32})$/)?.[1];
 const page=key?'job':location.hash==='#history'?'history':'home';
 for(const id of ['home','history','job'])$(id).hidden=page!==id;
 $('homeLink').classList.toggle('active',page!=='history');
 $('histLink').classList.toggle('active',page==='history');
 window.scrollTo(0,0);
 async function update(){
   if(ver!==routeVersion)return;
   try{
     if(page==='job'){
       const j=await api('jobs/'+key);
       if(ver!==routeVersion)return;
       if(busy(j)){progressPage(j);poll=setTimeout(update,1200)}
       else if(j.status==='done')resultPage(j);
       else if(j.status==='draft')location.hash='home';
       else errorPage(j);
     }else{
       const all=await api('jobs');
       if(ver!==routeVersion)return;
       $('activeDot').hidden=!all.some(busy);
       if(page==='history')historyList(all);
       if(all.some(busy))poll=setTimeout(update,page==='history'?2000:6000);
     }
   }catch(e){
     if(ver!==routeVersion)return;
     fail(e);
     if(page==='job'&&e.message.includes('找不到'))location.hash='history';
     else poll=setTimeout(update,4500);
   }
 }
 update();
}
window.addEventListener('hashchange',route);
route();

function selectSample(j,current,now,apply,retry=false){
 if(!j){
    modal('原视频音色','<p>上传视频后，网站会自动分离人声，提取一段中文作为音色参考，让同一音色朗读英文。你也可以指定一段只有目标人物说话的片段。</p><div class="dialogActions"><button class="primary" id="importForRef">选择视频</button></div>');
    $('importForRef').onclick=()=>{$('modal').close();$('file').click()};
    return;
 }
 const d=j.info.duration;
 const cap=Math.min(10,Math.max(1,Math.floor(d*10)/10));
 const auto=current.sampleStart==null;
 const init=Math.max(0,Math.min(auto?now:current.sampleStart,d-1));
 const begin=Math.floor(init*10)/10;
 const len=Math.min(cap,current.sampleLength||6);
 modal('选取原视频人声','<div class="sampling"><p>每次用一位说话人的音色为整条视频配音。建议选择 4 至 8 秒清晰、连续的独白，避开其他人声。</p><div class="modes"><button id="automatic">自动提取</button><button id="manual">手动选段</button></div><div id="autoInfo"><b>自动选取清晰人声</b><p>翻译时会先分离背景音，再从视频里提取参考音色。</p></div><div id="manualInfo"><div class="sampleField"><label for="startAt">起始时间（秒）</label><input id="startAt" type="number" step="0.1" min="0" max="'+Math.max(0,Math.floor((d-1)*10)/10)+'" value="'+begin+'"></div><input id="sampleSeek" type="range" min="0" step="0.1" max="'+Math.max(0,Math.floor((d-1)*10)/10)+'" value="'+begin+'" aria-label="选择取样起点"><div class="sampleField"><label for="spanAt">片段长度（秒）</label><input type="number" id="spanAt" min="1" max="'+cap+'" step="0.1" value="'+len+'"></div><div class="samplePlay"><span id="sampleRange"></span><button class="textButton" id="hearClip"></button></div><small>试听播放所选原片，合成时会先分离背景音。</small></div><small>请使用你有权使用的声音。音色相似度会受原声质量影响。</small><div class="dialogActions"><button class="outline" id="closeSample">取消</button><button class="primary" id="confirmSample">'+(retry?'确认并重试':'确认选择')+'</button></div></div>');
 let isAuto=auto;
 const clip=new Audio(),st=$('startAt'),span=$('spanAt'),seek=$('sampleSeek'),hear=$('hearClip');
 const clipStop=()=>{clip.pause();hear.innerHTML=icon('circlePlay')+'试听片段'};
 const start=()=>Math.min(+st.max,Math.max(+st.value,0)),length=()=>Math.min(cap,Math.max(1,+span.value),d-start());
 const clockText=v=>time(v)+'.'+(Math.round(v*10)%10);
 function draw(){
    clipStop();
    $('automatic').classList.toggle('chosen',isAuto);$('manual').classList.toggle('chosen',!isAuto);
    $('autoInfo').hidden=!isAuto;$('manualInfo').hidden=isAuto;
    $('sampleRange').textContent=clockText(start())+' – '+clockText(start()+length());
 }
 function normalize(){st.value=+start().toFixed(1);span.value=+length().toFixed(1);seek.value=st.value;draw()}
 $('automatic').onclick=()=>{isAuto=true;draw()};$('manual').onclick=()=>{isAuto=false;draw()};
 seek.oninput=()=>{st.value=seek.value;draw()};st.oninput=()=>{seek.value=start();draw()};
 span.oninput=draw;span.onchange=st.onchange=seek.onchange=normalize;
 hear.onclick=()=>{
    if(!clip.paused){clipStop();return}
    normalize();clip.src='/api/jobs/'+j.id+'/sample?start='+start()+'&length='+Math.max(1,length());
    clip.play().then(()=>hear.innerHTML=icon('stop')+'停止').catch(()=>hear.textContent='试听失败，请重试');
 };
 clip.onended=clipStop;
 $('modal').addEventListener('close',clipStop,{once:true});
 $('closeSample').onclick=()=>$('modal').close();
 $('confirmSample').onclick=()=>{
   $('modal').close();
   apply({sampleStart:isAuto?null:start(),sampleLength:isAuto?6:Math.max(1,+length().toFixed(2))});
 };
 draw();
}
