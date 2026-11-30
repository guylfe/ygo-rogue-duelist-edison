// One "Activate" for a card with several effects that can be activated now (Thronior on Discord, 2026-11-29: a player
// could not tell which of two Activate buttons was which). The chooser lists each effect with a short name and the
// effect's own text. Pure helpers: mobile.js builds the window on click only and passes the engine lookups in `ctx`.
//
// Where an explanation comes from:
//  - The effect's description id names the card whose strings it uses (code*16+n, or code<<20|n). The string is the
//    entry's name ("Unequip", "Destroy 1 monster"); generic hints ("Activate") fall back to "Effect N".
//  - The text: the card's own text split into its effects (sentences grouped, "X, OR Y" Union clauses split), and the
//    effect picked by the words its name shares with each part; effects left over take the remaining parts in order.
//    Randomized cards use their generated text the same way.
//  - Granted effects: a description from another card that the activating card's script never names is "From <that
//    card>" with that card's matching text. A system-string effect that the card's script never registers, while one of
//    your relics names the card ("Kazejin"), is "From <relic>" with the matching sentence of the relic text.

const STOP=new Set('a an and or the to of this that these those card cards your you can from on in for with its it is be by as at into this one 1 effect effects activate activated use used monster monsters their then also if when'.split(' '));
const GENERIC=/^(activate|activate effect|resolve effect|effect|use effect|chain)$/i;
// A sentence that carries on the effect before it rather than starting a new one.
const CONTINUES=/^(\(|then\b|also\b|otherwise\b|after that\b|afterwards\b|if you do\b|if not\b|in that case\b|this effect\b|this is\b|these effects\b|its effect\b|that (monster|card|target)\b|they\b|it (is|gains|loses|cannot|can)\b|each of these\b|neither\b|until the end\b|destroy it\b|return it\b)/i;
// "You can only use each effect of ... once per turn": a note for every effect of the card.
const CARD_LIMIT=/^you can only (use|activate) (each|1|one|this)\b/i;
const RULE=/^(cannot be (normal|special) summoned|must (first )?be|equip only to|this card cannot be|this card is (always )?treated)/i;

const clean=text=>String(text??'').replace(/(?:\r?\n)*\* The above text is unofficial[^\n]*/g,'').replace(/\r/g,'').trim();
// Sentences; a bracketed note ("(1 monster can only be equipped ... . If ..., destroy this card instead.)") stays whole.
const unclosed=s=>(s.match(/\(/g)||[]).length>(s.match(/\)/g)||[]).length;
function sentences(line){
 const out=[];
 // Japanese and Chinese: ①② marks start effects (a marked effect keeps its sentences together); unmarked text
 // splits at 。, which needs no space after it.
 const marked=/[①-⑳]/.test(line);
 const parts=line.split(marked?/(?=[①-⑳])/:/(?<=。)/).flatMap(part=>marked&&/[぀-ヿ㐀-鿿가-힯]/.test(part)?[part]:part.split(/(?<=[.!?]["')]?)\s+(?=["(●①-⑳A-Z])/));
 for(const s of parts.map(s=>s.trim()).filter(Boolean)){if(out.length&&unclosed(out[out.length-1]))out[out.length-1]+=' '+s;else out.push(s)}
 return out;
}
const lowerFirst=s=>/^[A-Z][a-z]/.test(s)?s[0].toLowerCase()+s.slice(1):s;
const end=s=>/[.!?)]$/.test(s)?s:s+'.';

// Union text: "you can either: A, OR: B" (PSCT) or "you can A, OR B" (older text) is two effects.
function splitOr(text){
 const either=text.match(/^(.*?\byou can\s+)either:?\s*(.+)$/i);
 if(either){const parts=either[2].split(/,?\s+OR:?\s+/);if(parts.length>1)return parts.map(p=>end(either[1]+lowerFirst(p.trim().replace(/[.,]$/,''))))}
 const or=text.split(/,\s+OR:?\s+/);
 if(or.length===2){const prefix=(or[0].match(/^(.*\byou can\s+)/i)||['',''])[1];return [end(or[0]),end(prefix+lowerFirst(or[1].replace(/\.$/,'')))]}
 return [text];
}

// The text split into its effects: [{text,activatable}]. Spells and Traps count every non-rule part as activatable.
export function splitEffects(text,{spellTrap=false}={}){
 const units=[],notes=[];
 // Text with circled-number marks: a line break without a mark carries on the marked effect.
 let body=clean(text);if(/[\u2460-\u2473]/.test(body))body=body.replace(/\n+(?![\u2460-\u2473\u25cf])/g,'');
 for(const line of body.split(/\n+|(?=●)/)){
  let fresh=true;
  for(const s of sentences(line.replace(/^●\s*/,''))){
   if(CARD_LIMIT.test(s)){notes.push(s);continue}
   if(!fresh&&units.length&&CONTINUES.test(s))units[units.length-1].text+=' '+s;
   else units.push({text:s});
   fresh=false;
  }
 }
 const out=[];
 for(const u of units)for(const text of splitOr(u.text)){
  const activatable=!RULE.test(text)&&(spellTrap||/\byou can\b|[:;]|\bactivate\b|\btribute this card\b/i.test(text));
  out.push({text:activatable&&notes.length?text+' '+notes.join(' '):text,activatable});
 }
 return out;
}

const stems=head=>[...new Set(String(head||'').toLowerCase().replace(/[^a-z0-9' ]+/g,' ').split(/\s+/).filter(w=>w.length>2&&!STOP.has(w)).map(w=>w.replace(/'s$/,'')).map(w=>w.length>5?w.slice(0,w.length-2):w))];
const hasStem=(text,stem)=>new RegExp('\\b'+stem.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'i').test(text)||stem==='gy'&&/\bgraveyard\b/i.test(text)||stem==='graveya'&&/\bgy\b/i.test(text);
export const matchScore=(head,text)=>stems(head).reduce((n,s)=>n+(hasStem(text,s)?1:0),0);

// The part of `units` that best explains each head; parts are used once while unused ones remain.
function assign(heads,units){
 const pool=units.map((u,i)=>({...u,i})).filter(u=>u.activatable),picked=new Array(heads.length).fill(null),used=new Set();
 const pairs=[];heads.forEach((h,e)=>pool.forEach(u=>{const s=matchScore(h,u.text);if(s>0)pairs.push({e,u:u.i,s})}));
 pairs.sort((a,b)=>b.s-a.s||a.u-b.u||a.e-b.e);
 for(const p of pairs)if(picked[p.e]===null&&!used.has(p.u)){picked[p.e]=p.u;used.add(p.u)}
 const rest=pool.filter(u=>!used.has(u.i));
 for(let e=0;e<heads.length;e++)if(picked[e]===null){const next=rest.shift();if(next){picked[e]=next.i;used.add(next.i)}else if(pool.length===1)picked[e]=pool[0].i}
 return picked;
}

// What a description id points at: {system} or {owner,index}. Mirrors engine.description.
export function descriptionOwner(desc,{isSystem,hasCard}){
 if(desc===undefined||desc===null||desc==='')return {none:true};
 let n;try{n=BigInt(desc)}catch{return {none:true}}
 if(!n)return {none:true};
 if(isSystem(String(n)))return {system:true};
 const modern=Number(n>>20n);if(modern&&hasCard(modern))return {owner:modern,index:Number(n&0xfffffn)};
 return {owner:Number(n>>4n),index:Number(n&15n)};
}

// A text in the player's language, part by part: the localized card text when it splits into as many parts as the
// English one, else the English part (official translations often word or order effects differently).
function localParts(units,local,spellTrap){
 if(!local)return null;
 const parts=splitEffects(local,{spellTrap});
 return parts.length===units.length?parts:null;
}
const show=(units,local,i)=>local?.[i]?.text||units[i]?.text||'';

// entries: [{description}] for the activations of one card. ctx: {code, name(code), text(code), spellTrap(code),
// describe(desc), isSystem(key), hasCard(code), script(code), randomized(code), alias(code), union(code),
// localText(code) (null in English), localRelic(text), relics:[{key,name,text}]}
// Returns [{head, source, text, number}] in the order of `entries`.
export function effectChoices(entries,ctx){
 const code=ctx.code,own=[],out=entries.map(()=>null);
 const script=String(ctx.script?.(code)||''),cardName=ctx.name(code),randomized=!!ctx.randomized?.(code);
 const ownCode=c=>c===code||ctx.alias?.(code)===c||ctx.alias?.(c)===code||ctx.name(c)===cardName;
 entries.forEach((entry,i)=>{
  const where=descriptionOwner(entry.description,ctx),said=String(ctx.describe(entry.description)||'').trim();
  // A Union's unequip is the Union rule's "Special Summon" string (system string 2): it says Unequip.
  const head=ctx.union?.(code)&&String(entry.description??'')==='2'?'Unequip':GENERIC.test(said)?'':said;
  // Another card's string, from a card this card's script never names: that card gave the effect.
  if(where.owner&&!ownCode(where.owner)&&!randomized&&ctx.hasCard(where.owner)&&!script.includes(String(where.owner))){
   out[i]={head,source:ctx.name(where.owner),text:cardPart(where.owner,head,ctx)};return;
  }
  // A system string the card's own script never sets, while a relic names this card: the relic gave it.
  if(where.system&&!script.includes(`SetDescription(${String(entry.description)})`)){
   const quoted=`"${cardName}"`,relics=(ctx.relics||[]).filter(r=>r.text?.includes(quoted));
   if(relics.length){const best=relics.map(r=>({r,s:Math.max(0,...splitEffects(r.text,{spellTrap:true}).map(u=>matchScore(head,u.text)))})).sort((a,b)=>b.s-a.s)[0];
    out[i]={head,source:best.r.name,text:relicPart(best.r,head,ctx)};return}
  }
  own.push({i,head,key:String(entry.description??'')});
 });
 // Effects that share one string (a randomized card's effects all use its first string) cannot be told apart by it:
 // those go by their place on the card instead, and show "Effect N".
 for(const o of own)if(own.filter(x=>x.key===o.key).length>1)o.head='';
 if(own.length){
  const spellTrap=ctx.spellTrap?.(code),units=splitEffects(ctx.text(code),{spellTrap}),local=localParts(units,ctx.localText?.(code),spellTrap);
  // Older Union text combines equipping and unequipping. A Union already in the
  // Spell & Trap Zone cannot equip itself, so that clause cannot label a live action.
  if(ctx.equipped&&ctx.union?.(code)){
   for(const unit of units)if(/\bequip (?:it|this card) to\b/i.test(unit.text)&&!/\bunequip\b/i.test(unit.text))unit.activatable=false;
  }
  const picked=assign(own.map(o=>o.head),units),active=units.filter(u=>u.activatable);
  own.forEach((o,k)=>{const at=picked[k];out[o.i]={head:o.head,source:'',text:at===null?clean(ctx.localText?.(code)||ctx.text(code)):show(units,local,at),part:at===null?0:active.indexOf(units[at])+1}});
 }
 // Unnamed effects are numbered by where their text sits on the card (or by their place in the list).
 return out.map((x,i)=>({head:x.head||'',source:x.source||'',text:x.text||'',number:x.part||i+1}));
}
// The part of a card's text that best explains `head` (the whole text when none shares a word).
function cardPart(owner,head,ctx){
 const spellTrap=ctx.spellTrap?.(owner),units=splitEffects(ctx.text(owner),{spellTrap}),local=localParts(units,ctx.localText?.(owner),spellTrap);
 const best=units.map((u,i)=>({i,s:matchScore(head,u.text)})).sort((a,b)=>b.s-a.s||a.i-b.i)[0];
 return best&&best.s>0?show(units,local,best.i):clean(ctx.localText?.(owner)||ctx.text(owner));
}
function relicPart(relic,head,ctx){
 const units=splitEffects(relic.text,{spellTrap:true}),local=localParts(units,ctx.localRelic?.(relic.text),true);
 const best=units.map((u,i)=>({i,s:matchScore(head,u.text)})).sort((a,b)=>b.s-a.s||a.i-b.i)[0];
 return best&&best.s>0?show(units,local,best.i):(ctx.localRelic?.(relic.text)||relic.text);
}

// Summoning procedures (Discord, 2026-11-29: a card had two summon conditions, one from Dragon Lord's Decree). The core
// lists the card once per procedure and then asks which with a SELECT_OPTION of the procedures' descriptions: no
// description or the card's own string is its own condition; another card's string is that card's; a system string
// (Decree's 1104) is the relic that can summon this card: the active relic whose text says "Special Summon" and fits the
// card best (its quoted name, its Type, Attribute, Fusion/Ritual frame, "Level N or higher").
// facts(code): {race, attribute, level, type}. Returns [{own, source, text}] in the order of `options`.
export function procedureChoices(options,ctx){
 const code=ctx.code,cardName=ctx.name(code),script=String(ctx.script?.(code)||''),facts=ctx.facts?.(code)||{};
 const spellTrap=false,units=splitEffects(ctx.text(code),{spellTrap}),local=localParts(units,ctx.localText?.(code),spellTrap);
 const rule=units.map((u,i)=>({u,i})).filter(({u})=>/summon/i.test(u.text)&&(RULE.test(u.text)||/special summon (this card|it)\b|can be special summoned|must (first )?be special summoned/i.test(u.text)));
 const ownText=rule.map(({i})=>show(units,local,i)).join(' ');
 const usedRelics=new Set();let ownTaken=false;
 return options.map(desc=>{
  const where=descriptionOwner(desc,ctx),fits=()=>(ctx.relics||[]).filter(r=>!usedRelics.has(r.name)).map(r=>({r,s:relicFit(r.text,cardName,facts)})).filter(x=>x.s>0).sort((a,b)=>b.s-a.s);
  // No description and no summoning rule in the card's text (Black Chaos Rite on Dark Magician of Chaos): a relic's.
  if(!ownTaken&&(where.none&&(ownText||!fits().length)||where.owner&&(where.owner===code||ctx.name(where.owner)===cardName||ctx.randomized?.(code)))){ownTaken=true;return {own:true,source:'',text:ownText}}
  if(where.owner&&ctx.hasCard(where.owner)&&ctx.name(where.owner)!==cardName&&!script.includes(String(where.owner)))return {own:false,source:ctx.name(where.owner),text:cardPart(where.owner,'Special Summon',ctx)};
  const relic=fits()[0];
  if(relic){usedRelics.add(relic.r.name);return {own:false,source:relic.r.name,text:relicPart(relic.r,'Special Summon',ctx)}}
  if(!ownTaken){ownTaken=true;return {own:true,source:'',text:ownText}}
  return {own:false,source:'',text:''};
 });
}
export function relicFit(text,name,{race='',attribute='',level=0,type=''}={}){
 if(!/special summon/i.test(text||''))return 0;
 let s=0;
 if(name&&text.includes(`"${name}"`))s+=5;
 for(const word of String(race).split(/\s*\/\s*/).filter(Boolean))if(new RegExp(`\b${word}\b`,'i').test(text))s+=2;
 if(attribute&&new RegExp(`\b${attribute}\b`).test(text))s+=1;
 for(const frame of ['Fusion','Ritual'])if(type.includes(frame)&&new RegExp(`\b${frame} Monster`,'i').test(text))s+=2;
 const higher=text.match(/Level (\d+) or higher/i),lower=text.match(/Level (\d+) or lower/i);
 if(higher){if(level<Number(higher[1]))return 0;s+=1}
 if(lower){if(level>Number(lower[1]))return 0;s+=1}
 return s;
}
