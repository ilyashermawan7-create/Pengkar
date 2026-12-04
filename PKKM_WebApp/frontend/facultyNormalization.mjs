import aliases from '../faculty_aliases.json';
export function normalizeFaculty(value){
  const text=String(value||'').trim();
  return aliases[text.normalize('NFKC').toLowerCase().replace(/\s+/g,' ')]||text;
}
