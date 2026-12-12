const fs = require('node:fs');
const path = require('node:path');
const kuromoji = require('./tools/node_modules/kuromoji');
const dict = path.join(__dirname, 'tools/node_modules/kuromoji/dict');
const names = new Map(Object.entries({
  '浅草':'あさくさ','秋葉原':'あきはばら','上野':'うえの',
  '東京':'とうきょう','原宿':'はらじゅく','渋谷':'しぶや','新宿':'しんじゅく',
  '大阪':'おおさか','京都':'きょうと','銀座':'ぎんざ','鎌倉':'かまくら',
  '池袋':'いけぶくろ','成田':'なりた','日本語':'にほんご','新幹線':'しんかんせん',
  '富士山':'ふじさん','浅草寺':'せんそうじ','雷門':'かみなりもん','清水寺':'きよみずでら',
  '金閣寺':'きんかくじ','銀閣寺':'ぎんかくじ','東京駅':'とうきょうえき'
}));
const kana = s=>s.replace(/[ァ-ヶ]/g,c=>String.fromCharCode(c.charCodeAt(0)-96));
const han = /[\p{Script=Han}々〆]/u;
function annotate(token) {
  const s = token.surface_form;
  if (!han.test(s)) return s;
  let reading = names.get(s) || token.reading;
  if (!reading || reading==='*') return s;
  reading = kana(reading);
  if (!/^[ぁ-ゖー]+$/u.test(reading)) return s;
  const parts = s.match(/[\p{Script=Han}々〆]+|[^\p{Script=Han}々〆]+/gu);
  if (parts.some(p=>!han.test(p)&&!/^[ぁ-ゖァ-ヶー]+$/u.test(p))) return s;
  const match = new RegExp('^'+parts.map(p=>han.test(p)?'(.+?)':kana(p)).join('')+'$','u').exec(reading);
  if (!match) return s;
  let j=1;
  return parts.map(p=>han.test(p)?'<r '+match[j++]+'>'+p+'</r>':p).join('');
}
kuromoji.builder({dicPath:dict}).build((err,tokenizer)=>{
  if(err) throw err;
  const input=JSON.parse(fs.readFileSync(0,'utf8'));
  const result=input.map(line=>{
    let last=0,out='';
    for(const token of tokenizer.tokenize(line)){
      const pos=line.indexOf(token.surface_form,last);
      if(pos<0) continue;
      out+=line.slice(last,pos)+annotate(token);
      last=pos+token.surface_form.length;
    }
    return out+line.slice(last);
  });
  process.stdout.write(JSON.stringify(result));
});
