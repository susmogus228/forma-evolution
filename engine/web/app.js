'use strict';
const $=s=>document.getElementById(s);
const names={
Core:'Ядро',Beam120:'Балка 120 мм',Beam180:'Балка 180 мм',Beam240:'Балка 240 мм',Fork:'Развилка',Hinge:'Шарнир',Servo:'Сервопривод',Slider:'Линейный привод',Spring:'Пружина',Contact:'Датчик касания',Range:'Дальномер',Gyro:'Гироскоп',Compute:'Вычислитель',Battery:'Батарея',Frame:'Рама',Panel:'Панель',Armor:'Защита',Flex:'Гибкая муфта',Motor:'Мотор',Damper:'Демпфер',Tendon:'Тяга',Gripper:'Захват',Wheel:'Колесо',Pressure:'Датчик давления',Encoder:'Энкодер',Accel:'Акселерометр',Camera:'Камера',Microphone:'Микрофон',Thermal:'Термодатчик',Resource:'Датчик ресурсов',Monitor:'Монитор',Memory:'Память',Solar:'Солнечная панель',Generator:'Генератор',Regen:'Рекуператор',Radiator:'Радиатор',Intake:'Приёмник',PowerLink:'Кабель',Repair:'Ремонтный блок',Nursery:'Инкубатор',Storage:'Склад',Recycler:'Переработчик',Radio:'Радио',Builder:'Монтажник'};
const reasons={finish:'Финиш',side:'Выход за границу',back:'Откат на 2 м',energy:'Не хватило энергии',time:'Время вышло'};
const results={blocked:'Нет места для крепления',add:'Установка',building:'Начало монтажа',budget:'Не хватило энергии',interrupted:'Монтаж не завершён',stop:'Остановка роста'};
const num=(x,n=2)=>Number(x).toFixed(n).replace(/^-0(?=\.0+$|$)/,'0').replace('.',',');
const set=(s,v)=>{const e=$(s);if(e.textContent!==String(v))e.textContent=v};
const show=(s,v)=>{$(s).hidden=!v};
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
const starter=location.protocol==='http:'&&['127.0.0.1','localhost'].includes(location.hostname);
const clamp=(n,x,y)=>Math.min(y,Math.max(x,n));
const nav=document.querySelector('nav');
let stage,data,item,clip,index=-1,at=0,duration=0,pre=0,running=false,speed=1,last=0,version=0,busy=false;
let state=null,viewRun=null,following=false,loading=false,timer=0,revision=0,navKey='',savedVersion=0;
const modes={base:'Обычный ход',grip:'Удержание сцепления',push:'Усиленный толчок',reverse:'Обратный ход',sync:'Согласованное движение'};
const causes={start:'Старт',steady:'Режим сохранён',slip:'Возможная пробуксовка',stall:'Привод под нагрузкой почти не движется',imbalance:'Приводы работают неравномерно',better:'Отклик улучшился',restore:'Возврат к прежнему режиму',retry:'Повторная попытка',idle:'Нет активных приводов'};
const changesRU={tread:'протектор',drive:'тяга',steering:'поворот',seed:'выбор вариантов сборки',pace:'темп',growth:'рост в пути',sync:'синхронизация',variation:'разброс команд',feedback:'обратная связь',phase:'фаза',amplitude:'амплитуда',taste:'предпочтение детали',orient:'ориентация',affinity:'сочетаемость',deep:'глубина ветви',threshold:'порог сборки',thrift:'расход ресурсов',symmetry:'симметрия',longitudinal:'продольная ось',lateral:'поперечная ось'};
function mutations(list){
  const labels=list.map(key=>changesRU[key.split('[')[0]]||'другой параметр');
  return [...new Set(labels)].map(k=>{
    const n=labels.filter(v=>v===k).length;
    return k+(n>1?' ×'+n:'');
  }).join(', ');
}
let updates=[];
const active=()=>state&&['running','starting','pausing'].includes(state.phase);
const attached=()=>!!viewRun&&viewRun===state?.run;
const current=()=>attached()&&data?.live&&data.runId===viewRun;
const selectedMap=()=>({terrain:$('terrain').value,surface:$('surface').value});
const population=()=>data?.population||32;
const goal=()=>data?.distance??2; // Unlabelled replays predate ten-metre races.
const labelGoal=meters=>set('distanceLabel','До финиша ('+meters+' м)');
function pin(){
  if(loading&&current()){++version;loading=false}
  following=false;controls();
}
const buffers=new Map();
window.experimentData=(id,raw)=>buffers.set(id,raw);
function fail(e){
  console.error(e);pause();
  set('notice','Не удалось показать опыт. '+e.message);show('notice',true);
}
async function unpack(bytes){
  const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return await new Response(stream).json();
}
async function load(){
  const v=++version;pause();viewRun=null;following=false;loading=true;controls();
  $('scene').style.visibility='hidden';
  show('notice',true);set('notice','Загружаю архивную запись…');
  set('title','Архив');set('headline','');show('ice',false);
  ['play','seek','info'].forEach(k=>$(k).disabled=true);
  show('builder',false);show('jump',false);nav.replaceChildren();set('label','Родословная');
  clip=null;data=null;item=null;window.recordFrame=undefined;
  const key=$('terrain').value+'-'+$('surface').value;
  try{
  if(!buffers.has(key)){
    await new Promise((resolve,reject)=>{
      const s=document.createElement('script');s.src='replays/'+key+'.js';
      s.onload=resolve;s.onerror=()=>reject(Error('Запись для этой трассы не найдена.'));document.head.append(s);
    });
  }
  const bytes=Uint8Array.from(atob(buffers.get(key)),c=>c.charCodeAt(0));
  const fresh=await unpack(bytes);
  if(v===version)install(fresh);
  }catch(error){if(v===version)fail(error)}
  finally{if(v===version){loading=false;controls()}}
}
function install(fresh){
  const reset=!fresh.live||data?.runId!==fresh.runId;
  $('scene').style.visibility='';
  data=fresh;index=-1;
  labelGoal(goal());
  if(reset){stage.setWorld(data.terrain,data.surface,goal());stage.resetView()}
  show('ice',data.terrain==='slope'&&data.surface==='ice');
  show('jump',data.live);set('label',data.live?'Поколение':'Родословная');
  nav.setAttribute('aria-label',data.live?'Лидеры завершённых поколений':'Выбрать поколение предков победителя');
  navKey='';nav.replaceChildren();
  if(!data.live)data.catalog.slice(0,data.count).forEach((a,i)=>{
    const b=document.createElement('button');b.textContent=a.generation;
    b.title='Поколение '+a.generation+' · №'+a.number+(a.changed?' · Изменилась сборка':'');
    b.setAttribute('aria-label',b.title);b.onclick=()=>select(i,!reduced);
    b.classList.toggle('changed',a.changed);nav.append(b);
  });
  show('builder',data.catalog.length>data.count&&data.clips[data.catalog[data.count].clip].added);
  ['play','info','seek'].forEach(k=>$(k).disabled=false);
  show('notice',false);show('progress',false);
  select(data.count-1,!reduced);
  window.recordFrame=(g,t)=>{
    if(data.live&&following)pin();
    pause();
    if(g<0)g=data.count+g;
    if(!data.catalog[g])throw Error('Поколение недоступно в текущем повторе.');
    if(g!==index)select(g,false);
    draw(t);
    return {duration,index,at,pre,id:item.id,parts:clip.parts.length,status:clip.status,seed:data.seed,
      surface:data.surface,terrain:data.terrain,visible:Number($('parts').textContent)};
  };
}
function pause(){running=false;set('play',at>=duration?'Сначала':'Пуск')}
function start(){if(!clip)return;if(at>=duration)draw(0);running=true;last=performance.now();set('play','Пауза')}
function select(i,autoplay=true){
  pause();item=data.catalog[i];index=i;clip=data.clips[item.clip];
  updates=Object.entries(clip.updates||{}).filter(([,u])=>u.mode)
    .map(([key,u])=>({...u,time:Number(u.time??Number(key)*.5)})).sort((a,b)=>a.time-b.time);
  stage.setBody(clip.parts);
  pre=clamp(.43*clip.startCount,2,5.4);
  duration=pre+clip.seconds;
  set('title',(data.live?'Отбор · ':'Архив · ')+(i>=data.count?'Отдельная особь':data.live?'Лидер поколения':'Линия победителя')+'  /  Серия '+data.seed);
  set('headline','Поколение '+item.generation+'  ·  №'+item.number);
  set('finished',item.finishes);set('finishLabel',data.live?'Финиши · поколение '+item.generation:'Финишировали');
  set('population',' / '+population());
  if(data.live){
    $('generation').value=item.generation;
    liveNav();
  }else for(let j=0;j<nav.children.length;j++){
    const b=nav.children[j];b.classList.toggle('selected',i===j);b.setAttribute('aria-pressed',String(i===j));
    if(i===j&&nav.scrollWidth>nav.clientWidth)nav.scrollLeft=b.offsetLeft-nav.offsetLeft-nav.clientWidth/2+b.offsetWidth/2;
  }
  set('builder',i===data.count?(data.live?'Лидер пок. '+item.generation:'К победителю'):'Рост в пути');
  draw(autoplay?0:pre);
  if(autoplay)start();else pause();
}
function frame(t){
  const a=clip.frames;
  let l=0,r=a.length;
  while(l+1<r){
    const mid=(l+r)>>1;
    if(a[mid][0]<=t+1e-7)l=mid;else r=mid;
  }
  return a[l];
}
function draw(seconds){
  at=clamp(seconds,0,duration);
  const assembling=at<pre-1e-7,t=Math.max(0,at-pre);
  const f=frame(t);
  let count=f[2],charge=f[1],note='';
  if(assembling){
    count=Math.min(clip.startCount,1+Math.floor(at*clip.startCount/pre));
    const p=clip.parts[count-1];charge=count===1?560:clip.log[count-2].energy;
    note='Сборка  '+count+' / '+clip.startCount+'　·　'+names[p.kind];
    if(count>1)note+='   −'+(data.kit[p.kind].build+(clip.tread&&p.kind==='Wheel'?4:0));
  }else{
    const e=clip.events.filter(e=>e.time<=t+1e-7).at(-1);
    note='Заезд　·　Смещение '+num(f[3])+' м';
    const mode=updates.findLast(u=>u.time<=t+1e-7);
    if(mode&&mode.mode!=='base')note=(modes[mode.mode]||'Заезд')+' · '+num(f[3])+' м';
    if(e&&(t-e.time<1.45||e.result==='building')){
      note=results[e.result]+(e.options.length&&e.result!=='stop'?'　·　'+names[e.options[0].kind]:'');
    }
    if(at>=duration-1e-6){
      note=reasons[clip.status]+'　·　'+num(clip.x)+' м за '+num(clip.seconds)+' с';
      charge=clip.energy;
    }
  }
  stage.draw(f.slice(3),count);
  set('parts',count);set('energy',num(charge,1));set('clock',num(f[0]));set('action',note);
  set('distance',num(Math.max(0,goal()-f[3])));$('seek').value=at/duration;
  if(!running)set('play',at>=duration?'Сначала':'Пуск');
}
function loop(now){
  if(running&&!document.hidden){
    draw(at+clamp(now-last,0,85)*.001*speed);
    if(at>=duration)pause();
  }
  last=now;requestAnimationFrame(loop);
}
function describe(e,i){
  const a=e.options[0];const installed=e.result==='add';
  let title=(i===null?num(e.time)+' с':i+'.')+' '+results[e.result];
  if(a&&e.result!=='stop')title+=' · '+names[a.kind];
  const options=e.options.map(v=>names[v.kind]+' → '+(v.parent==='core'?'ядро':'узел '+v.parent)+' / '+v.port+' / '+v.roll+'° · цена '+v.cost+' · оценка '+num(v.score)).join('<br>');
  const meta=installed?' · масса '+num(data.kit[a.kind].mass)+' кг · поддержание '+num(clip.tread&&a.kind==='Wheel' ? .12 : data.kit[a.kind].idle,3)+' ед/с':'';
  return '<details><summary>'+title+' · осталось '+num(e.energy,1)+'</summary><p>Энергия '+num(e.energy)+meta+'</p><p>'+(options||'Доступных вариантов нет.')+'</p></details>';
}
function reactionLog(){
  if(!updates.length)return '';
  if(updates.every(u=>u.reason==='idle'))return '<h3>Реакции в заезде</h3><p>В этой сборке нет активных приводов. Контроллер не мог изменить движение. Перемещение тела рассчитано по инерции, силе тяжести и контактам с трассой.</p>';
  const changes=updates.filter((u,i)=>u.changed||u.reason==='better'||u.reason==='slip'||u.reason==='stall'||u.issue&&u.issue!==updates[i-1]?.issue);
  const visible=changes.length?changes:updates.slice(0,1);
  let log='<h3>Реакции в заезде</h3><p>Смен режима движения — '+(clip.motion??updates.filter(u=>u.changed).length)+'. Каждые 0,5 с контроллер проверяет отклик приводов. Быстрое вращение без нагрузки может указывать на пробуксовку.</p>';
  log+='<ol class="log">'+visible.map(u=>{
    const cause=u.reason==='steady'&&u.issue?u.issue:u.reason;
    const line=(causes[cause]||'Проверка хода')+(cause==='idle'?'':' · '+(modes[u.mode]||'Прежний режим'));
    const metrics=[['Нагрузка',u.load],['Темп',u.rate],['Работа',u.work],['Отклик',u.yieldLocal]]
      .filter(([,v])=>Number.isFinite(v)).map(([k,v])=>k+' '+num(v)).join(' · ');
    return '<li><time>'+num(u.time,1)+' с</time><span>'+line+(metrics?'<small>'+metrics+'</small>':'')+'</span></li>';
  }).join('')+'</ol>';
  return log;
}
function report(){
  pause();if(data.live)pin();const b=clip.bill,p=item.parent;
  set('reportTitle','Поколение '+item.generation+' · Особь №'+item.number);
  let text='<p>'+reasons[clip.status]+'. Смещение вдоль трассы '+num(clip.x)+' м, боковое смещение '+num(clip.y)+' м. Финишировали '+item.finishes+' из '+population()+'.</p>';
  if(p!==null){
    text+='<p>Родитель из поколения '+(item.generation-1)+' — №'+(p%population()+1)+'. '+(item.mutations.length?'Изменённые параметры — '+mutations(item.mutations)+'.':'Потомок получил копию генома.')+'</p>';
    if(!data.live&&index>0&&index<data.count){
      const prev=data.clips[data.catalog[index-1].clip];
      text+='<p>Модулей с ядром у родителя и потомка — '+prev.parts.length+' и '+clip.parts.length+'. Каналов управления приводами — '+prev.nu+' и '+clip.nu+'.</p>';
    }
  }
  if(clip.tread&&clip.parts.some(p=>p.kind==='Wheel'))text+='<p>Протектор · +4 энергии за колесо, больше сопротивление качению, лучше сцепление на льду.</p>';
  text+=reactionLog();
  text+='<h3>Энергия</h3><p>Старт 560. Сборка '+num(b.birth)+', поддержание '+num(b.idle)+', команды '+num(b.control)+', датчики '+num(b.sensing)+', работа приводов '+num(b.work)+', монтаж в пути '+num(b.growth)+'. Остаток '+num(clip.energy)+'.</p>';
  text+='<h3>Выбор деталей на старте</h3><p>Ядро выбирает из доступных вариантов. Положительная оценка позволяет установить деталь. Раскройте шаг, чтобы сравнить цены, крепления и оценки.</p>'+clip.log.map((e,i)=>describe(e,i+1)).join('');
  text+='<h3>Во время движения</h3>'+(clip.events.length?clip.events.map(e=>describe(e,null)).join(''):'<p>Попыток установить новую деталь в заезде не было.</p>');
  text+='<h3>Как устроен опыт</h3>';
  if(data.live)text+='<p>Цель — пройти '+goal()+' м за минимальное время. '+(goal()===2?'В старой серии на оценку влияет и остаток энергии. ':'При одинаковом времени победителя определяет жеребьёвка. ')+'Если никто не финишировал, отбор учитывает продвижение до отката и положение в конце заезда. Боковой уход снижает оценку.</p><p>В поколении '+population()+' особи. Для следующего поколения алгоритм выбирает четырёх родителей и по возможности сохраняет разные конструкции. Лидер предыдущего поколения может не быть родителем текущего.</p>';
  else text+='<p>Архивный опыт в MuJoCo, '+data.count+' поколений по '+population()+' особи. Оранжевая точка над номером отмечает изменение сборки относительно родителя.</p>';
  text+='<p>Шаги сборки показаны ускоренно. '+(data.live?'В заезде возможны две попытки монтажа.':'В заезде возможна одна попытка монтажа.')+'</p>';
  if(data.catalog.length>data.count){
    text+='<h3>Другие особи в этой серии</h3>';
    data.catalog.slice(data.count).forEach((z,i)=>{
      text+='<button data-jump="'+(data.count+i)+'">Поколение '+z.generation+' · №'+z.number+(data.clips[z.clip].added?' · рост в пути':'')+'</button>';
    });
  }
  $('detail').innerHTML=text;
  $('detail').querySelectorAll('[data-jump]').forEach(b=>b.onclick=()=>{$('report').close();select(Number(b.dataset.jump),!reduced)});
  $('report').showModal();$('report').scrollTop=0;
}
function message(text){
  set('progress',text);show('progress',!!text);
}
function controls(){
  const on=active(),live=attached(),hasData=!!current();
  show('commands',!!state||!!$('commands').querySelector('a'));
  show('run',!!state&&!on);show('sessions',!!state&&!on);
  show('toggle',on||live&&state.phase==='paused');
  set('toggle',state?.phase==='pausing'?'Завершаем поколение…':on?'Пауза отбора':live&&state.goal&&state.goal!==state.distance?'Продолжить · '+state.distance+' м':'Продолжить отбор');
  $('toggle').classList.toggle('hot',!!on);
  $('toggle').disabled=busy||state?.phase==='pausing';
  $('sessions').disabled=busy;
  $('run').disabled=busy||on||loading;
  set('run',state?.goal&&(!data||goal()!==state.goal)?'Новый отбор · '+state.goal+' м':'Новый отбор');
  $('terrain').disabled=$('surface').disabled=busy||on;
  show('selection',live);
  $('generation').disabled=busy||!hasData;
  $('follow').disabled=!live||!state.generation||busy||loading||following&&item?.generation===state.generation&&index===0;
  set('follow',following&&item?.generation===state?.generation&&index===0?'Следим за лидером':'К лидеру');
  if(live){
    const label={starting:'Старт',running:'Идёт отбор',pausing:'Остановка',paused:'Отбор на паузе',error:'Ошибка отбора'};
    set('phase',(label[state.phase]||'Серия')+' · '+(state.generation?'поколение '+state.generation:'первое поколение'));
    $('phase').classList.toggle('active',!!on);
    trend();
    if(hasData)liveNav();
  }
}
function trend(){
  const rows=state.recent||[],lastRow=rows.at(-1);
  show('trend',!!lastRow);show('rate',!!lastRow);
  if(!lastRow)return;
  const pop=state.population||32;
  set('rate','Финиши '+lastRow.finishes+'/'+pop+' · форм '+lastRow.diversity);
  const timed=rows.every(r=>r.status==='finish');
  const values=rows.map(r=>timed?r.seconds:r.peakX??r.x);
  const unit=timed?' с':' м';
  set('trendText',(timed?'Время лидера ':'Пик лидера ')+num(values.at(-1))+unit);
  const low=Math.min(...values),high=Math.max(...values);
  const points=values.map((v,i)=>{
    const ratio=high-low<.005 ? .5 : (v-low)/(high-low);
    return (2+i*130/Math.max(1,values.length-1))+','+(3+21*(timed?ratio:1-ratio));
  }).join(' ');
  if($('trace').getAttribute('points')!==points)$('trace').setAttribute('points',points);
  $('chart').style.visibility=rows.length>1?'visible':'hidden';
  const title=(timed?'Время лидера':'Максимальное продвижение лидера')+', поколения '+rows[0].generation+'–'+lastRow.generation+
    '. От '+num(values[0])+unit+' до '+num(values.at(-1))+unit+'. Выше — лучше.';
  $('trend').title=title;$('chart').setAttribute('aria-label',title);
}
function liveNav(){
  const rows=(state.recent||[]).slice(-24);
  const first=Math.max(1,state.first||1);
  $('generation').min=first;$('generation').max=state.generation;
  $('generation').title='Завершённые поколения '+first+'–'+state.generation;
  const key=[state.run,first,state.generation].join(':');
  if(navKey!==key){
    const tail=nav.scrollWidth-nav.scrollLeft-nav.clientWidth<20||!navKey;
    const focused=document.activeElement?.dataset.generation;
    navKey=key;
    const existing=new Map([...nav.children].map(el=>[el.dataset.generation,el]));
    const buttons=rows.filter(r=>r.generation>=first).map(r=>{
      const number=String(r.generation);
      const b=existing.get(number)||document.createElement('button');
      b.dataset.generation=number;b.textContent=number;
      b.title='Поколение '+number+' · '+num(r.x)+' м · финишей '+r.finishes;
      b.setAttribute('aria-label',b.title);
      b.onclick=()=>watch(r.generation,false);
      return b;
    });
    nav.replaceChildren(...buttons);
    if(focused)buttons.find(b=>b.dataset.generation===focused)?.focus({preventScroll:true});
    if(tail||following)nav.scrollLeft=nav.scrollWidth;
  }
  for(const b of nav.children){
    const selected=Number(b.dataset.generation)===item.generation;
    b.classList.toggle('selected',selected);b.setAttribute('aria-pressed',String(selected));
  }
}
function centerSelected(){
  const button=nav.querySelector('.selected');
  if(!button)return;
  nav.scrollLeft+=button.getBoundingClientRect().left-nav.getBoundingClientRect().left+
    (button.offsetWidth-nav.clientWidth)/2;
}
async function request(path,body){
  const options={cache:'no-store',signal:AbortSignal.timeout(15000)};
  if(body)Object.assign(options,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const response=await fetch(path,options);
  if(!response.ok)throw Error(response.status===409?'Расчёт уже изменился. Проверьте статус отбора.':
    response.status===404?'Эта запись недоступна. Выберите другое поколение.':'Не удалось выполнить запрос к локальному серверу.');
  return response;
}
async function watch(number,follow){
  if(!attached()||!number||busy)return;
  const run=viewRun,v=++version;
  following=follow;loading=true;pause();controls();
  try{
    const response=await request('/result?'+new URLSearchParams({generation:number,run}));
    const fresh=await unpack(await response.arrayBuffer());
    if(v!==version||viewRun!==run)return;
    if(fresh.catalog[0].generation!==number||fresh.terrain!==state.terrain||fresh.surface!==state.surface||fresh.seed!==state.seed||(fresh.distance??2)!==(state.distance??2))
      throw Error('Получена запись другой серии.');
    fresh.runId=run;install(fresh);centerSelected();
  }catch(e){
    if(v===version){
      following=false;message('Не удалось открыть поколение '+number+'. '+e.message);
      if(!current())show('notice',false);
    }
  }finally{if(v===version){loading=false;controls()}}
}
function sync(s,force=false){
  const previous=state;
  state=s;
  const changed=s.run!==previous?.run;
  if(s.run&&(force||changed||active()&&!attached())){
    ++version;viewRun=s.run;loading=false;following=true;pause();
    $('report').close();$('saved').close();message('');
    $('terrain').value=s.terrain;$('surface').value=s.surface;
    if(!current()){
      $('scene').style.visibility='hidden';
      show('notice',true);set('notice',s.generation?'Загружаю лидера…':'Проверяю первое поколение…');
      set('title','Серия · '+s.seed);set('headline','Отбор до паузы');
      for(const k of ['play','seek','info'])$(k).disabled=true;
      show('builder',false);show('jump',false);nav.replaceChildren();set('label','Лидеры поколений');
      for(const k of ['finished','parts','energy','clock','distance'])set(k,'—');
      set('finishLabel','Финишировали');$('seek').value=0;
      labelGoal(s.distance??2);set('action','Цель · проехать '+(s.distance??2)+' м');show('ice',s.terrain==='slope'&&s.surface==='ice');
      clip=null;data=null;item=null;window.recordFrame=undefined;
    }
  }
  controls();
  if(s.phase==='error'){
    show('notice',false);message('Расчёт остановлен. '+(s.error||'Проверьте журнал сервера.'));
  }else if(attached()&&!s.generation&&s.phase==='paused'){
    set('notice','Отбор на паузе. Первое поколение ещё не готово.');
  }
  if(attached()&&following&&!loading&&!busy&&s.generation>0&&!document.hidden&&
    (!current()||item.generation!==s.generation&&(!running||reduced))){
    watch(s.generation,true);
  }
}
let offline=false;
async function poll(force=false){
  clearTimeout(timer);
  const token=revision;
  try{
    const next=await (await request('/status')).json();
    if(token!==revision)return;
    if(!next.continuous){
      const link=document.createElement('a');
      link.href='http://127.0.0.1:8778/';link.textContent='Открыть непрерывный отбор';
      $('commands').append(link);show('commands',true);return;
    }
    if(offline){offline=false;message('')}
    sync(next,force);
  }catch(e){
    if(token===revision&&state){offline=true;message('Сервер не отвечает. Восстанавливаю связь…')}
  }finally{
    if(token===revision&&state)timer=setTimeout(()=>poll(),950);
  }
}
async function command(path,payload={}){
  if(busy||!state)return;
  busy=true;++revision;clearTimeout(timer);message('');controls();
  let force=false;
  try{
    await request(path,payload);
    force=path!=='/pause';
  }catch(e){message(e.message)}
  finally{busy=false;await poll(force);controls()}
}
function mapLabel(k,v){
  return [...$(k).options].find(o=>o.value===v)?.textContent||v;
}
let choiceVersion=0;
async function switchWorld(){
  const requestId=++choiceVersion;
  if(!state)return load();
  const {terrain,surface}=selectedMap();
  try{
    const list=await (await request('/sessions')).json();
    if(requestId!==choiceVersion||busy||active())return;
    const chosen=list.sessions.find(r=>r.terrain===terrain&&r.surface===surface&&r.distance===state.goal);
    if(chosen)return command('/select',{run:chosen.run});
    return load();
  }catch(e){if(requestId===choiceVersion)message(e.message)}
}
async function sessions(){
  const token=++savedVersion;
  $('saved').showModal();set('runs','Ищу сохранённые серии…');
  try{
    const {sessions}=await (await request('/sessions')).json();
    if(token!==savedVersion||!$('saved').open)return;
    set('runs',sessions.length?'':'Сохранённых серий пока нет.');
    for(const s of sessions){
      const row=document.createElement('div'),meta=document.createElement('div');
      row.className='session';
      meta.textContent=mapLabel('terrain',s.terrain)+' · '+mapLabel('surface',s.surface);
      const small=document.createElement('small');
      small.textContent=(s.distance??2)+' м · Серия '+s.seed+' · Поколение '+s.generation;
      meta.append(small);
      const b=document.createElement('button');b.textContent='Продолжить';
      b.onclick=()=>{$('saved').close();command('/resume',{run:s.run})};
      const see=document.createElement('button');see.textContent='Открыть';
      see.onclick=()=>{$('saved').close();command('/select',{run:s.run})};
      row.append(meta,see,b);$('runs').append(row);
    }
    const arch=document.createElement('button');
    arch.textContent='Архив · 2 м · 30 поколений';
    arch.onclick=()=>{$('saved').close();load().catch(fail)};
    $('runs').append(arch);
  }catch(e){if(token===savedVersion)set('runs',e.message)}
}
async function boot(){
  controls();
  stage=await makeFormaStage($('scene'));
  $('camera').onclick=()=>stage.resetView();
  $('play').onclick=()=>{if(running){pin();pause()}else{if(loading)pin();start()}};
  $('seek').oninput=e=>{pin();pause();draw(Number(e.target.value)*duration)};
  $('speed').onclick=()=>{
    speed=speed===1?2:speed===2?4:speed===4?.5:1;set('speed',String(speed).replace('.',',')+'×');
  };
  $('builder').onclick=()=>{pin();select(index===data.count?data.count-1:data.count,!reduced)};
  $('close').onclick=()=>$('report').close();
  $('info').onclick=report;
  $('terrain').onchange=$('surface').onchange=()=>{show('progress',false);switchWorld().catch(fail)};
  $('run').onclick=()=>command('/run',selectedMap());
  $('toggle').onclick=()=>active()?command('/pause'):command('/resume',{run:state.run});
  $('sessions').onclick=sessions;$('back').onclick=()=>$('saved').close();
  $('generation').onfocus=pin;
  $('jump').onsubmit=e=>{e.preventDefault();watch($('generation').valueAsNumber,false)};
  $('follow').onclick=()=>watch(state.generation,true);
  new ResizeObserver(centerSelected).observe(nav);
  document.addEventListener('keydown',e=>{
    if(e.code==='Space'&&e.target===document.body&&clip&&!$('report').open){e.preventDefault();$('play').click()}
  });
  requestAnimationFrame(loop);
  if(starter)await poll();
  if(!attached())await load();
}
boot().catch(fail);
