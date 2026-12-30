// Strategic symbols. The small raster cutouts come only from the supplied screenshot.
const paintings={}, silhouettes={
 guard:'M2 1 L13 10 14 8 16 10 14 12 18 16 16 18 12 14 10 16 8 14 10 12 1 3Z M18 1 19 3 3 18 1 16Z M3 10 10 17 8 19 1 12Z',
 bow:'M2 2 Q22 2 18 18 L2 2 M2 2 L18 18 M2 17 18 1 M13 1 H18 V6',
 horse:'M7 19 Q9 15 7 10 L4 13 1 10 6 5 7 1 10 4 13 1 13 5 Q20 9 18 19Z M7 7 A1 1 0 1 0 9 7 A1 1 0 1 0 7 7',
 spear:'M1 16 13 5 12 3 19 1 17 8 15 7 4 19Z M4 1 10 6 8 9 1 4Z M12 14 14 12 19 17 17 19Z',
 helm:'M4 14 Q-2 0 11 1 Q17 1 19 7 L8 5 5 12 Z M7 15 Q5 5 13 7 L18 9 19 12 14 11 15 18 9 16 8 19Z',
 axe:'M2 6 Q5 0 15 2 L18 10 Q11 7 7 12Z M6 3 9 2 15 18 13 19Z',
 camp:'M9 1 11 1 11 5 17 5 19 9 16 9 16 17 19 17 19 19 1 19 1 17 4 17 4 9 1 9 3 5 9 5Z M6 8V17H14V8Z',
 hammer:'M2 6 7 1 13 1 19 7 15 11 10 6 4 10Z M8 7 12 10 5 19 1 16Z',
 wagon:'M1 3H4L5 5H19L16 12H6Z M5 16a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M12 16a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
 sail:'M9 1V13H2Z M11 3 18 13H11Z M1 14H19L15 19H5Z',
 watch:'M2 9 10 2 18 9 15 17 10 19 5 17Z M6 10Q10 4 14 10Q10 16 6 10 M8 10a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
 stone:'M9 2 Q15 -1 16 6 Q16 11 10 12 L4 19 2 17 7 10 Q4 6 9 2',
 siege:'M1 11 3 7 11 7 16 1 19 4 14 10 16 13 3 13Z M3 16a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0 M12 16a2.5 2.5 0 1 0 5 0a2.5 2.5 0 1 0-5 0',
 spirit:'M9 1H12V6H17V9H12V19H9V9H3V6H9Z',
 great:'M10 0 13 7 20 7 15 12 16 19 10 15 4 19 5 12 0 7 7 7Z',
 gun:'M1 15 8 9 9 10 18 1 19 3 12 11 16 15 14 16 10 13 5 19Z',
 ram:'M1 8 15 4 19 9 6 14 1 12Z M4 16H16V19H4Z'
};
const glyphs=Object.fromEntries(Object.entries(silhouettes).map(([k,v])=>[k,new Path2D(v)]));
function role(key){
 const families=[['camp',/SETTLER/],['hammer',/BUILDER|MILITARY_ENGINEER/],['stone',/SLINGER/],
  ['wagon',/TRADER|CHARIOT/],['horse',/HORSE|COURser|HUSSAR|KNIGHT/i],['bow',/ARCHER|CROSSBOW|HULCHE/],
  ['watch',/SCOUT|SPY/],['sail',/GALLEY|IRONCLAD|CARAVEL/],['spirit',/MISSIONARY|APOSTLE|GURU|CULTIST/],
  ['great',/GREAT/],['gun',/MUSKET|SHOT/],['spear',/PIKE|SPEAR|GAESATAE/],['ram',/RAM/],
  ['siege',/TREBUCHET|CATAPULT/],['helm',/WARRIOR|MAN_AT_ARMS/],['axe',/VAMPIRE/]];
 return families.find(([k,re])=>re.test(key))?.[0]||'guard'
}
function badge(c,x,y,r,s,key,hot){
 const k=role(key);
 c.save();c.translate(x,y);c.scale((r+1.5)/14,(r+1.5)/14);
 const flag=new Path2D(['hammer','camp','great','spirit'].includes(k)?
  'M0 -16 Q13 -7 15 10 Q0 17 -15 10 Q-13 -7 0 -16Z':
  k==='wagon'?'M0 -17 17 0 0 17 -17 0Z':'M0 -15 Q5 -11 14 -11 Q17 6 0 17 Q-17 6 -14 -11 Q-5 -11 0 -15Z');
 c.shadowColor='#161619aa';c.shadowBlur=3;c.shadowOffsetY=2;
 const grad=c.createLinearGradient(0,-14,0,15);grad.addColorStop(0,dark[s]);grad.addColorStop(1,'#080f24');
 c.fillStyle=grad;c.fill(flag);c.shadowColor='transparent';
 c.lineWidth=hot?3:1.6;c.strokeStyle=hot?'#ffec89':color[s];c.stroke(flag);
 c.translate(-10,-10);c.fillStyle=c.strokeStyle=hot?'#ffed9f':(s===0?'#82d9ff':s===1?'#ffac85':color[s]);
 if(paintings[key])c.drawImage(paintings[key],0,0,20,20);
 else if(k==='bow'){c.lineWidth=1.8;c.stroke(glyphs[k])}else c.fill(glyphs[k],'evenodd');
 c.restore()
}
const paintKey={
 DISTRICT_CITY_CENTER:'center',DISTRICT_INDUSTRIAL_ZONE:'factory',DISTRICT_HOLY_SITE:'temple',
 DISTRICT_LAVRA:'temple',DISTRICT_CAMPUS:'campus',DISTRICT_OBSERVATORY:'campus',DISTRICT_THEATER:'theatre',
 DISTRICT_GOVERNMENT:'shrine',DISTRICT_COMMERCIAL_HUB:'market',
 IMPROVEMENT_MINE:'mine',IMPROVEMENT_PLANTATION:'grove',IMPROVEMENT_LUMBER_MILL:'mill'
};
function ornament(c,key){
 const art=paintings[paintKey[key]];
 if(art&&art.naturalWidth){
  const width=key==='DISTRICT_CITY_CENTER'?87:key.startsWith('IMPROVEMENT')?67:74;
  const h=Math.min(85,width*art.naturalHeight/art.naturalWidth);
  c.save();c.shadowColor='#3b2d20ae';c.shadowOffsetY=4;c.shadowBlur=4;
  c.drawImage(art,-width/2,24-h,width,h);c.restore();return
 }
 function house(x,y,w,h,roof){
  poly(c,[[x-w,y],[x,y+6],[x+w,y],[x+w,y-h],[x-w,y-h]],'#f3d69d','#674529',2);
  poly(c,[[x,y+5],[x+w,y],[x+w,y-h],[x,y-h]],'#b09166');
  poly(c,[[x-w-3,y-h],[x,y-h-w],[x+w+3,y-h],[x,y-h+6]],roof,'#613322',2);
  c.fillStyle='#593922';c.fillRect(x-4,y-6,5,10);
 }
 function fence(x,y,w,h){
  c.strokeStyle='#5e432a';c.lineWidth=5;c.strokeRect(x,y,w,h);
  c.strokeStyle='#d8bc79';c.lineWidth=2;c.strokeRect(x-1,y-1,w,h)
 }
 if(key==='IMPROVEMENT_FARM'){
  for(let i=-3;i<=3;i++)poly(c,[[-37,i*6],[7,i*6-15],[33,i*6-5],[-8,i*6+10]],i%2?'#c7e05a':'#f7df87','#797432',1.4)
  house(-15,-6,11,14,'#b95228');house(4,-14,7,13,'#e49939')
 }else if(/HARBOR|DOCKYARD|BOATS|FISHERY/.test(key)){
  oval(c,0,6,30,13,'#33677b');poly(c,[[-33,0],[28,0],[16,17],[-18,17]],'#bd743c','#563d26',3);
  poly(c,[[-5,-32],[-6,0],[-27,-1]],'#fff0bf','#715543',2);
  poly(c,[[0,-25],[0,0],[22,0]],'#fff9e3','#715543',2);
  if(key.startsWith('DISTRICT'))house(23,16,10,29,'#c04722')
 }else if(/CAMPMENT|FORT/.test(key)){
  fence(-25,-19,50,37);for(const i of [-25,25])for(const j of [-18,17])house(i,j,9,14,'#ac3726');
  house(0,4,13,19,'#dd6739');c.fillStyle='#493720';c.fillRect(0,-46,2,25);
  poly(c,[[1,-47],[23,-41],[1,-35]],'#c72818','#802720')
 }else if(/QUARRY|METEOR/.test(key)){
  for(const i of [-22,0,22])poly(c,[[i-13,8],[i-6,-11],[i+7,-16],[i+15,6],[i+1,15]],'#a29985','#594c49',2)
 }else if(/PASTURE|DOME/.test(key)){
  fence(-29,-15,57,33);house(12,6,12,18,'#a54c2a');
  for(const j of [0,11]){oval(c,-14,j,8,4,'#f5e9d4');oval(c,-7,j,3,3,'#583725')}
 }else if(/GOODY|CAMP/.test(key)){
  poly(c,[[-25,15],[0,-25],[27,15]],'#f0b064','#693826',3);poly(c,[[-8,14],[0,-7],[8,14]],'#632d16')
 }else if(/AQUEDUCT|DAM/.test(key)){
  for(let j=-2;j<3;j++)house(j*14,j*5+5,7,23,'#538894')
 }else if(/WONDER/.test(key)){
  poly(c,[[0,-40],[36,9],[0,24],[-34,10]],'#ebba63','#7c4724',3);
  poly(c,[[0,-40],[36,9],[0,24]],'#bb702c')
 }else{house(0,9,20,26,'#9c4971');house(-23,14,12,17,'#d6855c')}
}
async function loadPaintings(source){
 await Promise.all(Object.entries(source).map(async ([key,raw])=>{
  const im=new Image();im.src='data:image/png;base64,'+raw;await im.decode();paintings[key]=im
 }));
 atlas.clear();rail(0);rail(1);draw()
}
