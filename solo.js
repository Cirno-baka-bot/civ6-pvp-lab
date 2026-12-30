// One recording per acting side, with a separate pre-game frame.
let perspective=-1;
function tickName(t){
 if(!solo)return String(t+1);
 const f=F[t];return f.by<0?'0':f.turn+(f.by===0?'蓝':'红')
}
function setupDuel(){
 $('switch').textContent=solo?'历史局':'AI 全局';
 $('switch').onclick=()=>{location.hash=solo?'history':'solo';location.reload()};
 $('scrub').max=F.length;
 if(!solo)return;
 document.title='列国纪 · 双 AI 征服战';
 document.body.classList.add('solo');
 document.querySelector('.sub').textContent='双 AI 征服战　·　独立规则';
 document.querySelector('.label').textContent='自博弈 · 非实机';
 $('ai').textContent='近战';
 $('home').textContent='复位';
 $('all').textContent='全知';
 $('all').onclick=()=>{perspective=perspective===1?-1:perspective+1;$('all').textContent=['全知','蓝方视野','红方视野'][perspective+1];draw()};
 document.querySelector('.stamp div').firstChild.textContent='下一手';
 $('next').setAttribute('aria-label','下一手');$('prev').setAttribute('aria-label','上一手');
 $('speed').value='800';
 const chapters=document.createElement('div');
 chapters.id='chapters';
 for(const [name,t] of [['开局',0],['扩城',F.findIndex(f=>f.s.some(p=>p.cities.length===2))],
  ['接战',F.findIndex(f=>f.hits.length)],['破城',F.findIndex(f=>f.events.some(e=>e.startsWith('攻占')))],['终局',last]]){
  if(t<0)continue;
  const button=document.createElement('button');button.textContent=name+' '+F[t].turn;
  button.onclick=()=>{clear();auto=true;seek(t)};
  chapters.append(button)
 }
 $('world').append(chapters);
 $('rules').innerHTML='<button class="close" aria-label="关闭">×</button><h2>双 AI · 边境征服</h2>'+
 '<p>两组策略各自训练 2,112 局。取各组验证排名第一的版本，冻结后在第 9000 号新地图交手。这是原创的离线实验，未加载《文明 VI》引擎或平衡 Mod。</p>'+
 '<p>开局各一名开拓者。蓝、红轮流行动，时间轴每格是一方行动结束，T0 是初始状态。每座城可生产部队、改良或设施。每方共 22 个征募名额，同时最多 12 支队伍。新兵下一次行动才能出手。</p>'+
 '<p>各方只看自己的视野，记住目击过的敌城。右下角全知按钮可切换地图视野。两侧面板和战报始终为观众提供完整信息。边界表示城镇周围一圈控制区。星号标记起始城市。</p>'+
 '<p>弓手射程两格。部队每次移动、休整或攻击一次。城防降到零即转手，驻军退场，城防恢复到 60。占领全部城市才获胜。90 回合仍未达成则平局。攻击用红线，移动用金色虚线。</p>'+
 '<p>点城市、科技或市政看完整变化。点下方战报查看本手的详细指令。时间轴菱形表示攻城易手。右上角可以切换到独立的近战实验或本地历史六人局。</p>';
 $('rules').querySelector('button').onclick=()=>$('rules').close();
 $('notice').role='button';$('notice').tabIndex=0;
 $('notice').onclick=()=>{pause();$('orders').showModal()};
 $('notice').onkeydown=e=>{if(e.key==='Enter')$('notice').click()};
 $('orders').querySelector('button').onclick=()=>$('orders').close();
}
function duelInfo(){
 const f=F[n],s=f.by;
 $('number').textContent=s<0?'开局 · T0':'第 '+f.turn+' 回合 · '+(s===0?'蓝':'红');
 $('progress').textContent='第 '+n+' / '+last+' 手';
 const moves=f.events.filter(x=>x.includes('→')).length;
 const notable=f.events.filter(x=>!x.includes('→')&&!x.includes('攻击')).reverse();
 const text=f.winner>=0?civ(f.winner)+' 占领全部 '+f.s[f.winner].cities.length+' 座城市 · 征服胜利':
 s<0?'各一名开拓者　·　点击播放，从选址开始':civ(s)+'　'+(notable[0]||(f.hits.length?f.hits.length+' 次交锋':moves+' 支部队移动'));
 $('notice').textContent=text+'　›';
 $('notice').classList.toggle('won',f.winner>=0);
 $('orderTitle').textContent=$('number').textContent+' · 行动记录';
 $('orderBody').innerHTML=(f.events.length?f.events:['本手没有移动、建造完成或战斗记录']).map(e=>'<p>'+e+'</p>').join('');
 $('orders').scrollTop=0;
 if(s>=0)panels[s].classList.add('activeSide');
 if(s>=0)panels[1-s].classList.remove('activeSide');
 if(s<0)panels.forEach(x=>x.classList.remove('activeSide'));
}
function duelFrame(){
 cx=(cols-1)/2+.25;
 cy=(rows-1)*Math.sqrt(3)/4;
 zoom=Math.min((W-(W>850?2*(panels[0].offsetWidth+32):24))/(cols+1.2),(L-111)/((rows+1)*.866));
}
function paper(){
 const bg=ctx.createRadialGradient(W*.52,L*.49,5,W/2,L/2,W*.65);
 bg.addColorStop(0,'#eedba7');bg.addColorStop(.65,'#ceb17c');bg.addColorStop(1,'#806338');
 ctx.fillStyle=bg;ctx.fillRect(0,0,W,L);
 ctx.lineWidth=1;ctx.strokeStyle='#76462026';
 for(let i=0;i<23;i++){
  ctx.beginPath();ctx.moveTo(W*.55,L*.43);ctx.lineTo(W*.55+W*Math.cos(i*turn/23),L*.43+W*Math.sin(i*turn/23));ctx.stroke()
 }
 for(let i=0;i<10;i++){ctx.beginPath();ctx.arc(W*.55,L*.43,W*(i+1)/13,0,turn);ctx.stroke()}
}
function vision(){
 if(!solo||perspective<0)return;
 const visible=new Set(at(perspective).sight);
 for(const j of ordered)if(!visible.has(j)){
  const [x,y]=screen(j);
  const seen=at(perspective).seen.includes(j);
  poly(ctx,verts.map(([a,b])=>[x+a*(zoom+1),y+b*(zoom+1)]),seen?'#887550':'#cfb684','#a58852',.8)
 }
}
function fire(){
 if(!solo)return;
 const f=F[n];
 for(const [j,k,loss,city] of f.hits){
  if(perspective>=0&&(!at(perspective).sight.includes(j)||!at(perspective).sight.includes(k)))continue;
  const a=point(j),b=point(k),rad=Math.atan2(b[1]-a[1],b[0]-a[0]);
  line(a,b,'#510e06',5);line(a,b,'#ff7744',2.7);
  ctx.save();ctx.translate((a[0]+b[0])/2,(a[1]+b[1])/2);ctx.rotate(rad);
  poly(ctx,[[7,0],[-4,5],[-2,0],[-4,-5]],'#ffc07d','#882618',1.5);ctx.restore()
 }
}
function losses(){
 if(!solo||perspective>=0)return;
 const counts=new Map();
 for(const [,k,d] of F[n].hits)counts.set(k,d+(counts.get(k)||0));
 for(const [j,loss] of counts){
  const [x,y]=point(j);
  const old=F[n-1].s[1-F[n].by].units.find(u=>u[2]===j);
  if(old&&!F[n].s[1-F[n].by].units.some(u=>u[0]===old[0])){
   ctx.save();ctx.globalAlpha=.52;
   badge(ctx,x,y,clamp(zoom*.32,6,15),1-F[n].by,old[1],false);
   ctx.restore();
   line([x-10,y-10],[x+10,y+10],'#ffe0bf',2);
   line([x-10,y+10],[x+10,y-10],'#ffe0bf',2)
  }
  ctx.textAlign='center';ctx.textBaseline='middle';ctx.font='bold 15px Arial';
  ctx.lineWidth=3;ctx.strokeStyle='#661a0d';ctx.fillStyle='#fff4cf';
  ctx.strokeText('−'+loss,x+16,y+16);ctx.fillText('−'+loss,x+16,y+16)
 }
}
