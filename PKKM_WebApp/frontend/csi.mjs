import schema from '../survey_schema.json' with {type:'json'};
import {average} from './statistics.mjs';

export const csiDivisor=()=>5;
export const questionDivisor=csiDivisor;

export const csiCategory=percent=>percent===null?'Belum ada nilai':percent>80?'Sangat puas':percent>65?'Puas':percent>50?'Cukup puas':percent>35?'Kurang puas':'Tidak puas';
export const csiMethod='Semua 20 pertanyaan menggunakan skala 1–5. CSI adalah rata-rata skor per pertanyaan (MSS) dibagi 5 dan dikalikan 100%. Setiap pertanyaan yang memiliki jawaban valid mendapat bobot yang sama (WF = 1/k, WS = WF × MSS). Jawaban kosong dan instrumen lama diabaikan. Hasil sementara jika belum semua pertanyaan terwakili.';
function summarizeItems(items,responses){
  const measured=items.filter(item=>item.mss!==null);
  for(const item of items){item.weight=item.mss===null?null:1/measured.length;item.weightedScore=item.weight===null?null:item.weight*item.mss;item.contribution=item.weightedScore===null?null:item.weightedScore/item.divisor*100;}
  const score=average(measured.map(item=>item.mss));
  const percent=score===null?null:score/5*100;
  const groups=schema.groups.map(group=>{
    const mss=average(group.items.map(number=>items[number-1].mss));
    const percent=mss===null?null:mss/csiDivisor(group.field)*100;
    return {...group,divisor:csiDivisor(group.field),score:mss,percent,status:csiCategory(percent)};
  });
  return {items,groups,score,percent,status:csiCategory(percent),coverage:measured.length,total:schema.questions.length,provisional:measured.length<schema.questions.length,responses};
}
export function calculateCsiFromStats(stats){
  return summarizeItems(schema.questions.map((question,index)=>{
    const data=stats?.items?.[index],count=data?.count||0;
    return {question,index,divisor:questionDivisor(index),count,mss:count?data.sum/count:null};
  }),stats?.responses||0);
}
export function calculateCsi(surveys){
  const full=surveys.filter(row=>row.answers?.length===schema.questions.length);
  const items=schema.questions.map((question,index)=>{
    const values=full.map(row=>row.answers[index]).filter(value=>typeof value==='number'&&Number.isFinite(value)&&value>=1&&value<=5);
    return {question,index,divisor:questionDivisor(index),count:values.length,mss:average(values)};
  });
  return summarizeItems(items,full.length);
}

// Aggregate question totals, so larger activities retain their response weight.
export function revisionCsi(batches, visibleIds) {
  const items = schema.questions.map(() => ({sum:0, count:0}));
  let responses = 0;
  for (const {id, count, sums} of batches) {
    if (!visibleIds.has(id)) continue;
    responses += count;
    items.forEach((item, i) => {
      item.sum += sums[i];
      item.count += count;
    });
  }
  return calculateCsiFromStats({items, responses});
}
