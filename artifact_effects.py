"""Core-backed rules for the expanded regular artifact pool."""
def effect(kind,amount,attribute=''):
 from variant_relics import effect as variant_effect
 result=variant_effect(kind)
 if result is not None:return result
 from approved_relic_effects import effect as approved_effect
 result=approved_effect(kind)
 if result is not None:return result
 from relic_fusions import effect as fused_effect
 result=fused_effect(kind)
 if result is not None:return result
 if kind=='loyalty':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_CANNOT_CHANGE_CONTROL) e:SetTargetRange(LOCATION_MZONE,0) Duel.RegisterEffect(e,0) end'''
 if kind=='this_life_mine':return '''do local used=false local e=Effect.GlobalEffect()
e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PAY_LPCOST)
e:SetCondition(function(e,tp,eg,ep,ev) return not used and ep==0 and ev>0 end)
e:SetOperation(function(e,tp,eg,ep,ev) if used then return end used=true Duel.Recover(0,ev,REASON_EFFECT) end)
Duel.RegisterEffect(e,0) end'''
 if kind=='boss_monster':return '''do local used=false local e=Effect.GlobalEffect()
e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_CHAINING)
e:SetCondition(function(e,tp,eg,ep,ev,re) if used or ep~=1 or not re or not re:IsHasProperty(EFFECT_FLAG_CARD_TARGET) then return false end
 local g=Duel.GetChainInfo(ev,CHAININFO_TARGET_CARDS) return g and g:IsExists(function(c) return c:IsControler(0) and c:IsMonster() and c:IsLevelAbove(7) end,1,nil) end)
e:SetOperation(function(e,tp,eg,ep,ev) if not used then used=true Duel.NegateEffect(ev) end end)
Duel.RegisterEffect(e,0) end'''
 if kind=='swap_base_ad':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_SWAP_BASE_AD)
e:SetTargetRange(LOCATION_MZONE,LOCATION_MZONE) Duel.RegisterEffect(e,0) end'''
 if kind=='spirit_may_return':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_SPIRIT_MAYNOT_RETURN)
e:SetTargetRange(LOCATION_MZONE,0) e:SetTarget(function(e,c) return c:IsType(TYPE_SPIRIT) end) Duel.RegisterEffect(e,0) end'''
 if kind=='archetype_atk':
  # Don Zaloog leads the Dark Scorpions but has no archetype code of his own.
  zaloog=lambda v:f' or {v}:IsCode(76922029)' if attribute=='0x1a' else ''
  # Dark Scorpion Squad also counts the Dark Scorpions and Don Zaloog in your GY (2026-11-16 balance picks).
  grave=f'+{amount}*Duel.GetMatchingGroupCount(function(m) return m:IsMonster() and (m:IsSetCard({attribute}){zaloog("m")}) end,0,LOCATION_GRAVE,0,nil)' if attribute=='0x1a' else ''
  return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0)
e:SetTarget(function(e,c) return c:IsFaceup() and (c:IsSetCard({attribute}){zaloog('c')}) end)
e:SetValue(function(e,c) return {amount}*Duel.GetMatchingGroupCount(function(m) return m:IsFaceup() and (m:IsSetCard({attribute}){zaloog('m')}) end,0,LOCATION_MZONE,LOCATION_MZONE,nil){grave} end)
Duel.RegisterEffect(e,0) end'''
 if kind=='terrorking_atk':return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0)
e:SetTarget(function(e,c) return c:IsFaceup() and c:IsCode({attribute}) end)
e:SetValue(function(e,c) return {amount}*Duel.GetMatchingGroupCount(function(m) return m~=c and m:IsFaceup() and m:IsSetCard(SET_ARCHFIEND) end,0,LOCATION_MZONE,LOCATION_MZONE,nil) end)
Duel.RegisterEffect(e,0) end'''
 if kind=='archfiend_cost':return '''do
 local standby_costs={}
 local function queue(c,amount,is_standby_monster)
  local refund=math.floor((tonumber(amount) or 0)/2)
  if refund<=0 then return end
  if is_standby_monster and standby_costs[c] then return end
  if is_standby_monster then standby_costs[c]=true end
  Duel.Recover(0,refund,REASON_EFFECT)
 end
 local paid=Effect.GlobalEffect()
 paid:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
 paid:SetCode(EVENT_PAY_LPCOST)
 paid:SetOperation(function(e,tp,eg,ep,ev,re,r,rp)
  local c=re and re:GetHandler()
  if ep==0 and c and c:IsSetCard(SET_ARCHFIEND) then
   local upkeep=Duel.GetTurnPlayer()==0 and Duel.IsPhase(PHASE_STANDBY) and c:IsMonster()
   queue(c,ev,upkeep)
  end
 end)
 Duel.RegisterEffect(paid,0)
 -- Pandemonium raises this event (its ID + 1; its search uses its ID) from its cost-replacement
 -- operation because replaced upkeep payments do not emit EVENT_PAY_LPCOST.
 local prevented=Effect.GlobalEffect()
 prevented:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
 prevented:SetCode(EVENT_CUSTOM+94585853)
 prevented:SetOperation(function(e,tp,eg,ep,ev,re,r,rp)
  local c=re and re:GetHandler()
  if ep==0 and c and c:IsControler(0) and c:IsMonster() and c:IsSetCard(SET_ARCHFIEND)
   and Duel.GetTurnPlayer()==0 and Duel.IsPhase(PHASE_STANDBY) then queue(c,ev,true) end
 end)
 Duel.RegisterEffect(prevented,0)
 local reset=Effect.GlobalEffect()
 reset:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS)
 reset:SetCode(EVENT_PHASE_START|PHASE_STANDBY)
 reset:SetCondition(function() return Duel.GetTurnPlayer()==0 end)
 reset:SetOperation(function() standby_costs={} end)
 Duel.RegisterEffect(reset,0)
end'''
 if kind=='rock_reposition':return '''do
 -- The core blocks position changes through these statuses, so clear them for your Rock monsters until one
 -- uses the freedom. That spends it for the turn and blocks the others again.
 local used,freed=0x7f34a3,0x7f34a4
 local function marked(c) return c:GetFlagEffect(freed)>0 end
 local function free(e,tp,eg)
  if Duel.GetFlagEffect(0,used)>0 then return end
  for c in eg:Iter() do
   if c:IsControler(0) and c:IsRace(RACE_ROCK) then
    c:SetStatus(STATUS_SUMMON_TURN,false) c:SetStatus(STATUS_SPSUMMON_TURN,false) c:SetStatus(STATUS_FLIP_SUMMON_TURN,false) c:SetStatus(STATUS_FORM_CHANGED,false)
    c:RegisterFlagEffect(freed,RESET_EVENT|RESETS_STANDARD|RESET_PHASE|PHASE_END,0,1)
   end
  end
 end
 local function spend()
  Duel.RegisterFlagEffect(0,used,RESET_PHASE|PHASE_END,0,1)
  for c in Duel.GetMatchingGroup(marked,0,LOCATION_MZONE,0,nil):Iter() do c:SetStatus(STATUS_SUMMON_TURN,true) c:ResetFlagEffect(freed) end
 end
 for _,code in ipairs({EVENT_SUMMON_SUCCESS,EVENT_SPSUMMON_SUCCESS,EVENT_MSET}) do
  local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(code) e:SetOperation(free) Duel.RegisterEffect(e,0)
 end
 -- A monster Set this turn flips with the relic's help; one Set earlier flips normally and may still move once.
 local flip=Effect.GlobalEffect() flip:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) flip:SetCode(EVENT_FLIP_SUMMON_SUCCESS)
 flip:SetOperation(function(e,tp,eg) if eg:IsExists(marked,1,nil) then spend() else free(e,tp,eg) end end) Duel.RegisterEffect(flip,0)
 local pos=Effect.GlobalEffect() pos:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) pos:SetCode(EVENT_CHANGE_POS)
 pos:SetOperation(function(e,tp,eg) if Duel.GetFlagEffect(0,used)==0 and eg:IsExists(marked,1,nil) then spend() end end) Duel.RegisterEffect(pos,0)
end'''
 if kind=='retry_toss':return '''do
 local id=0x7f34a1
 local coin=Effect.GlobalEffect() coin:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) coin:SetCode(EVENT_TOSS_COIN_NEGATE)
 coin:SetCondition(function(e,tp,eg,ep) return ep==0 and Duel.GetFlagEffect(0,id)==0 end)
 coin:SetOperation(function(e,tp,eg,ep,ev) if Duel.GetFlagEffect(0,id)>0 then return end --[[relic-ask]] if not Duel.SelectYesNo(0,id) then return end --[[relic-hint]] Duel.RegisterFlagEffect(0,id,RESET_PHASE|PHASE_END,0,1) Duel.TossCoin(ep,ev) end)
 Duel.RegisterEffect(coin,0)
 local dice=Effect.GlobalEffect() dice:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) dice:SetCode(EVENT_TOSS_DICE_NEGATE)
 dice:SetCondition(function(e,tp,eg,ep) return ep==0 and Duel.GetFlagEffect(0,id)==0 end)
 dice:SetOperation(function(e,tp,eg,ep,ev) if Duel.GetFlagEffect(0,id)>0 then return end --[[relic-ask]] if not Duel.SelectYesNo(0,id) then return end --[[relic-hint]] Duel.RegisterFlagEffect(0,id,RESET_PHASE|PHASE_END,0,1) Duel.TossDice(ep,ev&0xff,ev>>16) end)
 Duel.RegisterEffect(dice,0)
end'''
 if kind=='tribute_free':return '''do
 local function install(code)
  local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(code) e:SetTargetRange(LOCATION_HAND,0)
  e:SetTarget(function(e,c) return c:IsMonster() and c:IsLevelAbove(7) end)
  e:SetValue(function(e,c) return 1 end) Duel.RegisterEffect(e,0)
 end
 install(EFFECT_DECREASE_TRIBUTE) install(EFFECT_DECREASE_TRIBUTE_SET)
end'''
 if kind=='fusion_time':
  # each_card: a Tag partner's Extra Deck is only reachable on their turn.
  from approved_relic_effects import each_card
  start,finish=each_card('fc','Duel.GetMatchingGroup(Card.IsType,0,LOCATION_EXTRA,0,nil,TYPE_FUSION)')
  return '''do
 '''+start+'''
  local e=Effect.CreateEffect(fc) e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_SPSUMMON_PROC)
  e:SetProperty(EFFECT_FLAG_UNCOPYABLE) e:SetRange(LOCATION_EXTRA) e:SetValue(SUMMON_TYPE_FUSION)
  e:SetCondition(function(e,c)
   if c==nil then return true end
   local tp=c:GetControler() local mg=Duel.GetMatchingGroup(Card.IsAbleToGraveAsCost,tp,LOCATION_MZONE,0,nil)
   return c:IsCanBeSpecialSummoned(e,SUMMON_TYPE_FUSION,tp,true,false) and c:CheckFusionMaterial(mg,nil,tp)
  end)
  e:SetTarget(function(e,tp,eg,ep,ev,re,r,rp,chk,c)
   if chk==0 then local mg=Duel.GetMatchingGroup(Card.IsAbleToGraveAsCost,tp,LOCATION_MZONE,0,nil) return c:CheckFusionMaterial(mg,nil,tp) end
   local mg=Duel.GetMatchingGroup(Card.IsAbleToGraveAsCost,tp,LOCATION_MZONE,0,nil)
   local sg=Duel.SelectFusionMaterial(tp,c,mg,nil,tp)
   if not sg or #sg==0 then return false end sg:KeepAlive() e:SetLabelObject(sg) return true
  end)
  e:SetOperation(function(e,tp,eg,ep,ev,re,r,rp,c)
   local sg=e:GetLabelObject() if not sg then return end
   Duel.SendtoGrave(sg,REASON_MATERIAL|REASON_FUSION) sg:DeleteGroup() e:SetLabelObject(nil)
  end)
  fc:RegisterEffect(e)'''+finish+'''
end'''
 if kind=='starting_field_spell':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_STARTUP)
e:SetOperation(function(e) e:Reset() local g=Duel.GetMatchingGroup(function(c) return c:IsSpell() and c:IsType(TYPE_FIELD) and c:IsAbleToHand() end,0,LOCATION_DECK,0,nil) if #g>0 then Duel.SendtoHand(g:RandomSelect(0,1),0,REASON_RULE) end end) Duel.RegisterEffect(e,0) end'''
 if kind=='starting_low_level':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_STARTUP)
e:SetOperation(function(e) e:Reset() local g=Duel.GetMatchingGroup(function(c) return c:IsMonster() and c:IsSetCard(0x41) and c:IsLevelAbove(1) and c:IsLevelBelow(4) and c:IsAbleToHand() end,0,LOCATION_DECK,0,nil) if #g>0 then Duel.SendtoHand(g:RandomSelect(0,1),0,REASON_RULE) end end) Duel.RegisterEffect(e,0) end'''
 if kind=='standby_zombie_revive':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PHASE_START|PHASE_STANDBY) e:SetCountLimit(1)
e:SetCondition(function() return Duel.GetTurnPlayer()==0 and Duel.GetFieldGroupCount(0,LOCATION_MZONE,0)==0 and Duel.GetLocationCount(0,LOCATION_MZONE)>0 end)
e:SetOperation(function(e) local g=Duel.GetMatchingGroup(function(c) return c:IsRace(RACE_ZOMBIE) and c:IsCanBeSpecialSummoned(e,0,0,false,false,POS_FACEUP_DEFENSE) end,0,LOCATION_GRAVE,0,nil) if #g>0 then Duel.SpecialSummon(g:RandomSelect(0,1),0,0,0,false,false,POS_FACEUP_DEFENSE) end end) Duel.RegisterEffect(e,0) end'''
 if kind=='starting_union':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_STARTUP)
e:SetOperation(function(e) e:Reset() local g=Duel.GetMatchingGroup(function(c) return c:IsMonster() and c:IsType(TYPE_UNION) and c:IsAbleToHand() end,0,LOCATION_DECK,0,nil) if #g>0 then Duel.SendtoHand(g:RandomSelect(0,1),0,REASON_RULE) end end) Duel.RegisterEffect(e,0) end'''
 if kind=='starting_ritual':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_STARTUP)
e:SetOperation(function(e) e:Reset() local g=Duel.GetMatchingGroup(function(c) return c:IsType(TYPE_RITUAL) and (c:IsMonster() or c:IsSpell()) and c:IsAbleToHand() end,0,LOCATION_DECK,0,nil) if #g>0 then Duel.SendtoHand(g:RandomSelect(0,1),0,REASON_RULE) end end) Duel.RegisterEffect(e,0) end'''
 if kind=='starting_level_up':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_STARTUP)
e:SetOperation(function(e) e:Reset() if Duel.IsExistingMatchingCard(Card.IsCode,0,LOCATION_HAND,0,1,nil,25290459) then return end local g=Duel.GetMatchingGroup(Card.IsCode,0,LOCATION_DECK,0,nil,25290459) if #g>0 then Duel.SendtoHand(g:GetFirst(),0,REASON_RULE) else Duel.SendtoHand(Duel.CreateToken(0,25290459),0,REASON_RULE) end end) Duel.RegisterEffect(e,0) end'''
 # Surgery relics: `attribute` lists every owned Surgery attribute ("LIGHT|FIRE"). The first replaces
 # your monsters' attribute and each further relic adds one; passives.py emits this once per duel.
 if kind=='attribute':
  value='|'.join('ATTRIBUTE_'+a for a in attribute.split('|') if a)
  return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_CHANGE_ATTRIBUTE) e:SetTargetRange(LOCATION_HAND|LOCATION_DECK|LOCATION_GRAVE|LOCATION_MZONE,0) e:SetTarget(function(e,c) return c:IsMonster() end) e:SetValue({value}) Duel.RegisterEffect(e,0) end'''
 if kind=='overcharge':return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0) e:SetTarget(function(e,c) return c:IsFaceup() and c:IsRace(RACE_THUNDER) end) e:SetValue(function(e,c) return {amount}*Duel.GetMatchingGroupCount(function(x) return x:IsFaceup() and x~=c and x:IsRace(RACE_THUNDER) end,0,LOCATION_MZONE,0,nil) end) Duel.RegisterEffect(e,0) end'''
 if kind=='kindred_bond':
  bonus=f'function(e,c) return {amount}*Duel.GetMatchingGroupCount(function(x) return x:IsFaceup() and x~=c and x:IsRace(c:GetRace()) end,0,LOCATION_MZONE,0,nil) end'
  return '\n'.join(f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode({code}) e:SetTargetRange(LOCATION_MZONE,0) e:SetTarget(function(e,c) return c:IsFaceup() end) e:SetValue({bonus}) Duel.RegisterEffect(e,0) end''' for code in ('EFFECT_UPDATE_ATTACK','EFFECT_UPDATE_DEFENSE'))
 if kind in ('backrow_atk','banished_atk'):
  location='LOCATION_ONFIELD' if kind=='backrow_atk' else 'LOCATION_REMOVED'
  check='c:IsFaceup() and c:IsSpellTrap()' if kind=='backrow_atk' else 'c:IsFaceup() and c:IsMonster()'
  return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0) e:SetValue(function() return {amount}*Duel.GetMatchingGroupCount(function(c) return {check} end,0,{location},{location},nil) end) Duel.RegisterEffect(e,0) end'''
 if kind=='hand_level':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PHASE_START|PHASE_STANDBY) e:SetCountLimit(1)
e:SetCondition(function() return Duel.GetTurnPlayer()==0 end)
e:SetOperation(function()
 local g=Duel.GetMatchingGroup(function(c) return c:IsMonster() and c:IsLevelAbove(2) end,0,LOCATION_HAND,0,nil)
 if #g==0 then return end
 --[[relic-hint]] local c=g:RandomSelect(0,1):GetFirst()
 local d=Effect.CreateEffect(c) d:SetType(EFFECT_TYPE_SINGLE) d:SetCode(EFFECT_UPDATE_LEVEL) d:SetValue(-1) d:SetReset(RESET_EVENT|(RESETS_STANDARD&~RESET_TOFIELD)|RESET_PHASE|PHASE_END) c:RegisterEffect(d)
end) Duel.RegisterEffect(e,0) end'''
 if kind=='normal_spell_immune':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_IMMUNE_EFFECT) e:SetTargetRange(LOCATION_MZONE,0)
e:SetTarget(function(e,c) return c:IsType(TYPE_NORMAL) end) e:SetValue(function(e,te) return te:IsActiveType(TYPE_SPELL) and te:GetOwnerPlayer()==1 end) Duel.RegisterEffect(e,0) end'''
 # Reads every lowering effect on the monster and gives half of it back. Same reader as Token Resonance.
 # Relics that read every other bonus on a monster (Stand Tall, Token Resonance) skip each other's value functions, listed
 # in a shared weak table. Reading them called back and forth until Lua's stack overflowed, on every stat check
 # (2026-11-04: Magic Mirror copying Stand Tall). Stand Tall also applies once per duel, however many copies there are.
 if kind=='halve_debuffs':return '''do local readers=__stat_readers or setmetatable({},{__mode='k'}) __stat_readers=readers
 local function soften(code) return function(e,c) local total=0
 for _,other in ipairs({c:GetCardEffect(code)}) do if other~=e then local v=other:GetValue() if type(v)=='function' then if readers[v] then v=nil else v=v(other,c) end end if type(v)=='number' and v<0 then total=total-v end end end
 return math.floor(total/2) end end
if Duel.GetFlagEffect(0,95381720)==0 then Duel.RegisterFlagEffect(0,95381720,0,0,1)
for _,code in ipairs({EFFECT_UPDATE_ATTACK,EFFECT_UPDATE_DEFENSE}) do local f=soften(code) readers[f]=true local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(code) e:SetTargetRange(LOCATION_MZONE,0) e:SetValue(f) Duel.RegisterEffect(e,0) end end end'''
 if kind in ('guard_weakest','guard_strongest'):
  better='<' if kind=='guard_weakest' else '>'
  # One monster only, so equal ATK can never leave a whole field that cannot be attacked.
  return f'''do local function guarded() if Duel.GetFieldGroupCount(0,LOCATION_MZONE,0)<2 then return nil end local best=nil
 for c in Duel.GetMatchingGroup(Card.IsFaceup,0,LOCATION_MZONE,0,nil):Iter() do if not best or c:GetAttack(){better}best:GetAttack() then best=c end end return best end
local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_CANNOT_BE_BATTLE_TARGET) e:SetTargetRange(LOCATION_MZONE,0) e:SetTarget(function(e,c) return c==guarded() end) e:SetValue(aux.imval1) Duel.RegisterEffect(e,0) end'''
 if kind=='protection_charm':return ''
 # Only an activated card effect counts: relic and curse damage comes from continuous global effects.
 if kind=='first_effect_damage':return '''do local last=-1 local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_CHANGE_DAMAGE) e:SetProperty(EFFECT_FLAG_PLAYER_TARGET) e:SetTargetRange(1,0)
e:SetValue(function(e,re,val,r) if val>0 and (r&REASON_EFFECT)~=0 and re and re:IsActivated() and last~=Duel.GetTurnCount() then last=Duel.GetTurnCount() return 0 end return val end) Duel.RegisterEffect(e,0) end'''
 if kind=='hot_deck':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_DRAW)
e:SetCondition(function(e,tp,eg,ep,ev) return ep==1 and ev>0 and Duel.GetTurnCount()>0 end)
e:SetOperation(function(e,tp,eg,ep,ev) Duel.DiscardDeck(1,ev,REASON_EFFECT) end) Duel.RegisterEffect(e,0) end'''
 if kind=='token_defender':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PHASE_START|PHASE_END) e:SetCountLimit(1)
e:SetCondition(function() return Duel.GetTurnPlayer()==0 and Duel.GetFieldGroupCount(0,LOCATION_MZONE,0)==0 and Duel.GetLocationCount(0,LOCATION_MZONE)>0 end)
e:SetOperation(function() Duel.SpecialSummon(Duel.CreateToken(0,60764582),0,0,0,false,false,POS_FACEUP_DEFENSE) end) Duel.RegisterEffect(e,0) end'''
 if kind=='standby_revive':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PHASE_START|PHASE_STANDBY) e:SetCountLimit(1)
local function can(c,e) return c:IsMonster() and c:IsCanBeSpecialSummoned(e,0,0,false,false) end
e:SetCondition(function(e) return Duel.GetTurnPlayer()==0 and Duel.GetLocationCount(0,LOCATION_MZONE)>0 and Duel.IsExistingMatchingCard(can,0,LOCATION_GRAVE,0,1,nil,e) end)
e:SetOperation(function(e) --[[relic-ask]] Duel.Hint(HINT_SELECTMSG,0,HINTMSG_SPSUMMON) Duel.SpecialSummon(Duel.SelectMatchingCard(0,can,0,LOCATION_GRAVE,0,1,1,nil,e),0,0,0,false,false,POS_FACEUP) end) Duel.RegisterEffect(e,0) end'''
 if kind=='weak_normals_stand':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_INDESTRUCTABLE_EFFECT) e:SetTargetRange(LOCATION_MZONE,0)
e:SetTarget(function(e,c) return c:IsType(TYPE_NORMAL) and c:IsLevelBelow(3) end) e:SetValue(1) Duel.RegisterEffect(e,0) end'''
 # Unionize: counts equipped cards that are Union monsters by printed type (an equipped Union is treated as an Equip Card).
 if kind=='union_equip_atk':return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0)
e:SetValue(function(e,c) return {amount}*c:GetEquipGroup():FilterCount(function(x) return x:GetOriginalType()&TYPE_UNION~=0 end,nil) end) Duel.RegisterEffect(e,0) end'''
 if kind=='token_atk':return f'''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_UPDATE_ATTACK) e:SetTargetRange(LOCATION_MZONE,0)
e:SetTarget(function(e,c) return c:IsType(TYPE_TOKEN) end) e:SetValue({amount}) Duel.RegisterEffect(e,0) end'''
 # Reads every other boost on the Token and adds it again, so relics, equips and Field Spells all double.
 if kind=='token_double':return '''do local readers=__stat_readers or setmetatable({},{__mode='k'}) __stat_readers=readers
 local function double(code) return function(e,c) local total=0
 for _,other in ipairs({c:GetCardEffect(code)}) do if other~=e then local v=other:GetValue() if type(v)=='function' then if readers[v] then v=nil else v=v(other,c) end end if type(v)=='number' and v>0 then total=total+v end end end
 return total end end
for _,code in ipairs({EFFECT_UPDATE_ATTACK,EFFECT_UPDATE_DEFENSE}) do local f=double(code) readers[f]=true local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(code) e:SetTargetRange(LOCATION_MZONE,0)
 e:SetTarget(function(e,c) return c:IsType(TYPE_TOKEN) end) e:SetValue(f) Duel.RegisterEffect(e,0) end end'''
 if kind=='token_burn':return f'''do local function lost(c) return c:IsType(TYPE_TOKEN) and c:IsReason(REASON_DESTROY) and c:IsPreviousControler(0) end
local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_LEAVE_FIELD)
e:SetCondition(function(e,tp,eg) return eg:IsExists(lost,1,nil) end)
e:SetOperation(function(e,tp,eg) Duel.Damage(1,{amount}*eg:FilterCount(lost,nil),REASON_EFFECT) end) Duel.RegisterEffect(e,0) end'''
 if kind=='standby_bounce':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_PHASE_START|PHASE_STANDBY) e:SetCountLimit(1) e:SetCondition(function() return Duel.GetTurnPlayer()==0 end)
e:SetOperation(function()
 local g=Duel.GetMatchingGroup(function(c) return c:IsSpellTrap() and c:IsAbleToHand() end,0,LOCATION_ONFIELD,LOCATION_ONFIELD,nil)
 if #g==0 then return end
 --[[relic-ask]] Duel.Hint(HINT_SELECTMSG,0,HINTMSG_RTOHAND)
 local chosen=g:Select(0,1,1,nil)
 Duel.SendtoHand(chosen,nil,REASON_EFFECT)
end) Duel.RegisterEffect(e,0) end'''
 if kind=='countdown':return '''do local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) e:SetCode(EVENT_ADJUST) e:SetOperation(function(e) e:Reset() local c=Duel.CreateToken(0,95308449) Duel.SendtoHand(c,0,REASON_RULE) end) Duel.RegisterEffect(e,0) end'''
 if kind=='field_double':return '''do
 for _,code in ipairs({EFFECT_UPDATE_ATTACK,EFFECT_UPDATE_DEFENSE}) do
  local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(code) e:SetTargetRange(LOCATION_MZONE,LOCATION_MZONE)
  e:SetValue(function(e,c)
   local total=0
   for _,bonus in ipairs({c:GetCardEffect(code)}) do
    local source=bonus:GetHandler()
    if bonus~=e and source and source:IsControler(0) and source:IsLocation(LOCATION_FZONE) and source:IsFaceup() and source:IsType(TYPE_FIELD) and not source:IsDisabled() then
     local value=bonus:GetValue()
     if type(value)=='function' then value=value(bonus,c) end
     if type(value)=='number' and value>0 then total=total+value end
    end
   end
   return total
  end)
  Duel.RegisterEffect(e,0)
 end
end'''
 if kind=='third_banish':return '''do
 -- Cost-legality probes must predict redirection without advancing the counter.
 if not RogueGraveGate then
  RogueGraveGate={count=0,pending={},probing=0}
  local state=RogueGraveGate
  for _,name in ipairs({'IsAbleToGraveAsCost','IsAbleToHandAsCost','IsAbleToDeckAsCost','IsAbleToExtraAsCost','IsAbleToRemoveAsCost'}) do
   local original=Card[name]
   if original then Card[name]=function(...)
    state.probing=state.probing+1
    local result=table.pack(pcall(original,...))
    state.probing=state.probing-1
    if not result[1] then error(result[2]) end
    return table.unpack(result,2,result.n)
   end end
  end
  local e=Effect.GlobalEffect() e:SetType(EFFECT_TYPE_FIELD) e:SetCode(EFFECT_TO_GRAVE_REDIRECT)
  e:SetProperty(EFFECT_FLAG_SET_AVAILABLE|EFFECT_FLAG_IGNORE_IMMUNE)
  e:SetTargetRange(LOCATION_ALL,LOCATION_ALL)
  e:SetTarget(function(e,c) return not c:IsType(TYPE_TOKEN) end)
  e:SetValue(function(e,c,r)
   if state.probing>0 then return (state.count+1)%3==0 and LOCATION_REMOVED or 0 end
   local ordinal=state.pending[c]
   if not ordinal then state.count=state.count+1 ordinal=state.count state.pending[c]=ordinal end
   return ordinal%3==0 and LOCATION_REMOVED or 0
  end)
  Duel.RegisterEffect(e,0)
  local moved=Effect.GlobalEffect() moved:SetType(EFFECT_TYPE_FIELD|EFFECT_TYPE_CONTINUOUS) moved:SetCode(EVENT_MOVE)
  moved:SetOperation(function(e,tp,eg) for c in eg:Iter() do state.pending[c]=nil end end)
  Duel.RegisterEffect(moved,0)
 end
end'''
 return None
