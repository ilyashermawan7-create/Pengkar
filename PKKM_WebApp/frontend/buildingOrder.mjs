const natural=new Intl.Collator('id',{numeric:true,sensitivity:'base'});
function rank(value){
 const text=String(value||'').trim().replace(/^(?:gedung|gd)\.?\s*/i,'');
 const code=text.match(/\(\s*(\d+|[a-f])\s*\)\s*$/i)?.[1]
   ||text.match(/^(\d+|[a-f])(?:$|[\s._-])/i)?.[1];
 if(code&&/^\d+$/.test(code)&&Number(code)>=1&&Number(code)<=12)return Number(code);
 if(code&&/^[a-f]$/i.test(code))return 13+code.toUpperCase().charCodeAt(0)-65;
 return 100;
}
export function compareBuildings(a,b){return rank(a)-rank(b)||natural.compare(String(a),String(b));}
export function sortBuildings(values){return [...values].sort(compareBuildings);}
export function sortBuildingRows(rows){return [...rows].sort((a,b)=>compareBuildings(a.gedung,b.gedung));}
