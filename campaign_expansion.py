import variant_relics
import campaign_acts as acts
import challenge_levels
"""Nine-duel progression and persistent profile integration."""
import random,uuid,json,time
import shop_rewards,card_rarity,archetype_relics,relic_affinity
from collections import Counter
import storage
from content import *
import passives,unlocks,encounters,endless
import cursed_relics,approved_relics as ar
import relic_fusions
import random_cards

BOUNTY_OBJECTIVES=(
 {'id':'ritual_summon','title':'Ritual Summon','description':'Ritual Summon a monster this Duel.'},
 {'id':'fusion_summon','title':'Fusion Summon','description':'Fusion Summon a monster this Duel.'},
 {'id':'five_monsters','title':'Full Field','description':'Control at least 5 monsters at once this Duel.'},
 {'id':'eleven_activations','title':'Keep the Pressure','description':'Activate at least 11 cards or effects this Duel.'},
 {'id':'over_3000_atk','title':'Heavy Hitter','description':'Control a monster with over 3,000 ATK this Duel.'},
)

def bounty_complete(objective,events,by_id):
 if not objective:return False
 key=objective.get('id')
 if key in ('ritual_summon','fusion_summon'):
  mask=0x80 if key=='ritual_summon' else 0x40
  return any(e.get('kind')=='summon' and (by_id.get(int(e.get('card',0)),{}).get('data',{}).get('type',0)&mask) for e in events)
 if key=='five_monsters':
  return any(e.get('kind')=='duel_metrics' and max(int(e.get('peak_monsters',0)),int(e.get('peak_field',0)))>=5 for e in events)
 if key=='eleven_activations':return sum(1 for e in events if e.get('kind')=='activate')>=11
 if key=='over_3000_atk':return any(e.get('kind')=='duel_metrics' and int(e.get('peak_attack',0))>3000 for e in events)
 return False

# These effects require buying or changing card stock, unavailable to fixed-deck characters.
FIXED_DECK_UNUSED_SHOP_EFFECTS=frozenset({
 'archetype_stock','like_archfiend','like_exodia','like_toon','like_ritual',
 'single_stamp','pack_refund','purchase_clone','faulty',
 'approved_booster_shelf','approved_duelist_catalogue','approved_prospector_lens',
 'approved_morphing_jar_2','approved_deck_thinning','approved_card_picker','random_pack',
})

# Sanga of the Thunder, Kazejin, Suijin (Gate Calling).
GATE_TRIO=frozenset({25955164,62340868,98434877})
# Relics offered only while the current Deck holds a card they need (by name, so alternate artworks count).
# "Dark Magician" monsters include the archetype (0x10a2), so Dark Sage counts too (data/card-archetype-rules.json, 2026-11-19).
DECK_NEEDS={'magicians_bond':lambda c:bool(c['data']['type']&1) and ('Dark Magician' in c['name'] or any(int(x)&0xfff==0xa2 and int(x)&0x1000 for x in c['data'].get('setcodes',[]))),
 'blue_eyes_radiance':lambda c:c['name']=='Blue-Eyes White Dragon'}

def shop_relic_eligible(run,key):
 if run.get('cards_only'):return False
 character=CHARACTERS[run['character']]
 effect=ART_INFO[key]['effect']
 # Fused relics only come from fusing, and a fused set's pieces are not offered again.
 if key in relic_fusions.KEYS or relic_fusions.absorbed(run,key):return False
 # Deck Assembler still cannot buy cards, but he edits his deck, so a lower minimum helps him.
 if (copies_deck(run) or character.get('engine_deck')) and effect in FIXED_DECK_UNUSED_SHOP_EFFECTS and (fixed_deck(run) or effect!='approved_deck_thinning'):return False
 if key in ar.CHOICE_RELICS and run.get('history_mode')=='tag':return False
 if not archetype_relics.has_member(key,run):return False
 # Absolute Random above challenge level 3 waits until this character has beaten that level (random_cards.allowed).
 if key=='absolute_random' and not random_cards.allowed(run):return False
 # Gate Calling only shows up while the current Deck holds Sanga of the Thunder, Kazejin or Suijin (user, 2026-11-14).
 if key in ('gate_calling','jin_trio') and not {run['pool'][i] for i in run.get('selected',[]) if i<len(run.get('pool',[]))}.intersection(GATE_TRIO):return False
 # Likewise Magician's Bond needs a "Dark Magician" monster in the Deck, Blue-Eyes Radiance a Blue-Eyes White Dragon (user, 2026-11-15).
 if key in DECK_NEEDS:
  import campaign as g
  if not any(DECK_NEEDS[key](g.BY_ID[cid]) for cid in {run['pool'][i] for i in run.get('selected',[]) if i<len(run.get('pool',[]))} if cid in g.BY_ID):return False
 # Singleton Pact fixes the deck rules these relics would change.
 if key in ('deck_thinning','broken_limiter') and ar.has(run,'cursed_singleton_pact'):return False
 if key=='deck_thinning' and run.get('secret_challenge'):return False
 # Engine converts this bonus into an extra reward-deck choice.
 return not (copies_deck(run) and effect=='reward_card')

# Fortune's Favorite (user, 2026-11-18): the archetype relics a pack supports, an archetype counting as present when the
# pack holds at least PACK_ARCHETYPE_CARDS different cards of it. Card-specific and loadout-only relics are left out.
PACK_ARCHETYPE_CARDS=2
# Tag teams split one shop, so it sells two more booster packs (Nemu on Discord, user agreed 2026-11-20). Packs, not
# singles: the booster row is the shop's short row (3 offers beside two 5-card shelves), and 5 packs line up with those
# shelves on every screen. Singles and relics stay as in solo play.
TAG_EXTRA_PACKS=2
def shop_pack_count(run):
 if run.get('cards_only'):return 5
 return (4 if ar.has(run,'booster_shelf') else 3)+(TAG_EXTRA_PACKS if run.get('history_mode')=='tag' else 0)
_pack_relics={}
def pack_archetype_relics(pack_id):
 if pack_id in _pack_relics:return _pack_relics[pack_id]
 import campaign as g
 pack=PACK_BY_ID.get(pack_id) or {}
 cards=[g.BY_ID[cid] for cid in {*pack.get('common',[]),*pack.get('rare',[])} if cid in g.BY_ID]
 cursed=set(cursed_relics.approved());out=[]
 for key in ARTIFACTS:
  effect=ART_INFO.get(key,{}).get('effect','')
  if key in RETIRED_ARTIFACTS or key in cursed or key in relic_fusions.KEYS or key in archetype_relics.SPECIFIC_CARDS or effect=='terrorking_atk' or effect.startswith('variant_'):continue
  test=archetype_relics.member_test(key,{'pool':[],'artifacts':[]})
  if test is None or test is True:continue
  if len({c['name'] for c in cards if test(c)})>=PACK_ARCHETYPE_CARDS:out.append(key)
 _pack_relics[pack_id]=out;return out

def install(g):
 g.CARDS=era_cards()+custom_cards.CARDS
 g.BY_ID={c['id']:c for c in g.CARDS};g.BY_NAME={c['name']:c for c in g.CARDS}
 # Pre-errata cards keep their passcode; the build bundles the matching script.
 for cid,row in json.loads((g.ROOT/'data/pre-errata.json').read_text(encoding='utf8'))['cards'].items():g.BY_ID[int(cid)]['desc']=row['desc']
 # Dev notes for confusing old rulings go after the card's text (data/card-dev-notes.json).
 for cid,row in json.loads((g.ROOT/'data/card-dev-notes.json').read_text(encoding='utf8'))['cards'].items():
  if int(cid) in g.BY_ID and row['en'] not in g.BY_ID[int(cid)]['desc']:g.BY_ID[int(cid)]['desc']+=' '+row['en']
 # Cards always treated as an archetype's card (data/card-archetype-rules.json): its setcodes and a line after the text,
 # set apart like Summoned Skull's. tools/build_android.py gives the engine the same setcodes.
 for cid,row in json.loads((g.ROOT/'data/card-archetype-rules.json').read_text(encoding='utf8'))['cards'].items():
  card=g.BY_ID.get(int(cid))
  if not card:continue
  setcodes=card['data'].setdefault('setcodes',[])
  setcodes.extend([code for code in (int(s,16) for s in row['setcodes']) if code not in setcodes])
  if row['en'] not in card['desc']:card['desc']+='\n\n'+row['en']
 aliases={int(k):v for k,v in json.loads((g.ROOT/'data/card-aliases.json').read_text()).items()}
 g.CHARACTERS=CHARACTERS;g.ARTIFACTS=ARTIFACTS;g.OPPONENTS=['Act I']*3+['Act II']*3+['Act III']*3
 def ensure_bounty(run,rng=random,force=False):
  if 'bounty_list' not in run.get('artifacts',[]):
   run.pop('bounty_objective',None)
   return None
  if force or not run.get('bounty_objective'):
   previous=(run.get('last_bounty') or {}).get('id')
   choices=[item for item in BOUNTY_OBJECTIVES if item['id']!=previous] or list(BOUNTY_OBJECTIVES)
   objective=dict(rng.choice(choices))
   objective['reward']=rng.randint(50,120)
   run['bounty_objective']=objective
  elif 'reward' not in run['bounty_objective']:
   run['bounty_objective']=dict(run['bounty_objective'],reward=rng.randint(50,120))
  return run['bounty_objective']
 def load_run(slot=None):
  slot=storage.active_slot() if slot is None else slot
  def valid(r):
   try:
    random_cards.install(r)
    return (isinstance(r,dict) and 0<=r['character']<len(CHARACTERS) and 0<=r['round']<=12
     and 0<=r['lp'] and 0<=r['gold']
     and len(r['pool'])<=MAX_POOL and all(aliases.get(c,c) in g.BY_ID for c in r['pool'])
     and all(isinstance(i,int) and 0<=i<len(r['pool']) for i in r['selected'])
     and len(set(r['selected']))==len(r['selected'])
     and all(a in ARTIFACTS or a in ar.REMOVED for a in r.get('artifacts',[]))
     and r.get('stage','draft') in ('draft','shop','duel','gameover','complete','starter','act_transition'))
   except (KeyError,TypeError): return False
  r=storage.read(storage.run_path(slot),None,valid)
  # Older runs could outgrow the caps; bring them back in rather than refuse the save.
  if r:r['gold']=min(r['gold'],MAX_COINS);r['lp']=min(r['lp'],MAX_LP)
  if r and r.get('stage')=='gameover':storage.archive_run(r);storage.clear_run(slot);return None
  if r:
   normalize_pack_references(r)
   migrated_boosters=acts.migrate_booster_offers(r)
   if r.get('challenge_level',0)>=6:r.setdefault('persistent_curses',list(r.get('curses',[])))
   shop_rewards.normalize_run(r)
   # Retire removed relics without invalidating an existing run.
   ar.drop_removed(r)
   ar.reconcile_turn_order(r)
   r['_save_slot']=slot
   r['content_unlocks_earned']=[]
   r['pool']=[aliases.get(c,c) for c in r['pool']]
   r['guaranteed']=[aliases.get(c,c) for c in r['guaranteed']]
   r['packs']=[[aliases.get(c,c) for c in p] for p in r.get('packs',[])]
   for item in r.get('shop',[]):
    if item['kind']=='single':item['id']=aliases.get(item['id'],item['id'])
   for k,v in dict(version=3,stage='draft',curses=[],boss_cursed=[],purchased=0,artifacts=[],history=[],shop=[],duel=None,routes=[],opponent=None).items():r.setdefault(k,v)
   if r['stage']=='duel' and r['duel'] and 'opponent_variant_act' not in r['duel']:
    r['duel']['opponent_variant_act']=acts.duel_variant(g,r)
   if r.get('stage')!='duel' and (r['round']+1)%3==0 and len(r.get('routes',[]))>1:
    r['routes']=r['routes'][:1];r['opponent']=r['routes'][0]
   if r['version']<3:r['shop']=[];r['version']=3
   if r.get('boss_rules')!=3:
    r['boss_rules']=3
    if r['stage']!='duel':r['routes']=[];r['curses']=[];r['boss_curse']=None
   if r.get('campaign_rules')!=4:
    r['campaign_rules']=4;r['routes']=[];r['curses']=[];r['boss_curse']=None
    if r['round']>=RUN_LENGTH and r['stage']!='gameover':r['round']=RUN_LENGTH;r['stage']='complete'
   r.setdefault('stats',{});r.setdefault('unlocks_earned',[]);r.setdefault('started_at',time.time())
   bounty_reward_migrated=r.get('stage')!='duel' and 'bounty_list' in r.get('artifacts',[]) and 'reward' not in (r.get('bounty_objective') or {})
   if r.get('stage')!='duel':ensure_bounty(r)
   # Repair old over-limit decks without discarding owned cards or resetting a run.
   counts=Counter();selected=[]
   for i in sorted(set(r['selected'])):
    key=g.limit_identity(r['pool'][i])
    if ar.copy_limit(r) is None or counts[key]<ar.copy_limit(r):selected.append(i);counts[key]+=1
   r['selected']=selected
   if r['stage']!='duel' and not r.get('encore_active') and r['round']<RUN_LENGTH:
    boss=(r['round']+1)%BOSS_EVERY==0
    curated=acts.opponent_rules(r)
    reserved=()
    if curated and not boss:
     import boss_preview
     plan=boss_preview.planned(r)
     if plan:reserved=(plan['opponent'],)
    eligible=acts.encounter_opponents(r,deck_round(r),reserved=reserved)
    available=set(eligible)-{r['character'],*r.get('defeated_opponents',[]),*reserved}
    count=1 if boss else min(5,len(available)) if curated else 5
    saved_count=len(r['routes'])
    # Adding natives can raise the capacity of an old act's saved offers.
    valid_count=0<saved_count<=count if curated and not acts.route_limited(r) else saved_count==count>0
    if not valid_count or any(i not in available for i in r['routes']):routes(r)
   import boss_preview
   if boss_preview.ensure(r,random,route_choices,boss_curse_block):save(r)
   if r.get('reward_rules')!=5 and r['stage']!='duel':
    r['route_rewards']=shop_rewards.route_rewards(r['routes'],random,storage.profile(),r)
    r['reward_rules']=5;save(r)
   if r['stage']=='shop' and (not r['shop'] or any(not item['sold'] and ((item['kind']=='single' and not unlocks.card_allowed(g.BY_ID[item['id']])) or (item['kind']=='pack' and not unlocks.available('pack',item['id']))) for item in r['shop'])):restock(r)
   if r['stage']=='shop':
    repair_rng=random.Random(f"{r.get('pack_seed', r['started_at'])}:shop:{r.get('act')}:{r['round']}") if migrated_boosters else random
    migrated_boosters=ensure_shop_packs(r,repair_rng) or migrated_boosters
   if migrated_boosters:save(r)
   if bounty_reward_migrated:save(r)
  if r:
   challenge_levels.suppress(r)
   endless.mark_final(r)
   if cursed_relics.pending(r):cursed_relics.create_offer(r)
  return r
 def save(run):
  if '_save_slot' not in run:run['_save_slot']=storage.active_slot()
  run['gold']=min(run['gold'],MAX_COINS)
  run['last_played_at']=time.time()
  storage.archive_run(run)
  if run.get('stage')=='gameover':storage.clear_run(run['_save_slot'])
  else:storage.write(storage.run_path(run['_save_slot']),run)
 def open_pack(name,rng=random,run=None,*,personal=False):
  p=PACK_BY_ID.get(name) or next((p for p in PACKS if p['name']==name and p['region']=='EN'),None)
  if not p:raise ValueError('Unknown booster')
  p=acts.edition(run,p,personal=personal)
  # Expanded draft boosters: nine cards even for five-card OCG originals,
  # otherwise four packs cannot reliably make a legal 20-card draft.
  profile=storage.profile()
  if not unlocks.available('pack',p['id'],profile):raise ValueError('This booster is still locked. See Collection unlocks.')
  common=[cid for cid in p['common'] if unlocks.card_allowed(g.BY_ID[cid],profile)]
  rare=[cid for cid in p['rare'] if unlocks.card_allowed(g.BY_ID[cid],profile)]
  basic=[cid for cid in set(common if p.get('draft_only') else common+rare+p.get('starter_support',[])) if g.normal_starter(cid) and unlocks.card_allowed(g.BY_ID[cid],profile)]
  if not basic and not p.get('shop_only'):raise ValueError('Booster has no playable starter monsters.')
  # Reserve the premium slot first; exclude already-pulled identities everywhere.
  def unique(pool):
   seen=set();out=[]
   for cid in pool:
    key=g.card_identity(cid)
    if key not in seen:seen.add(key);out.append(cid)
   return out
  common,rare,basic=unique(common),unique(rare),unique(basic)
  all_cards=unique(common+rare+basic)
  if len(all_cards)<9:raise ValueError('Booster needs at least nine different cards.')
  premium=card_rarity.choose(rare or common,rng,p.get('rarity_weights'));used={g.card_identity(premium)}
  starters=[cid for cid in basic if g.card_identity(cid) not in used]
  count=max(0,min(3,len(basic))-int(g.normal_starter(premium)))
  pulls=card_rarity.sample(starters,min(count,len(starters)),rng)
  used.update(g.card_identity(cid) for cid in pulls)
  while len(pulls)<8:
   available=[cid for cid in common if g.card_identity(cid) not in used]
   if not available:available=[cid for cid in all_cards if g.card_identity(cid) not in used]
   # A pack's rarity_weights also tune its common draws, e.g. Polymerization in fusion packs.
   cid=card_rarity.choose(available,rng,p.get('rarity_weights'));pulls.append(cid);used.add(g.card_identity(cid))
  return pulls+[premium]
 def route_choices(run,rng=random,avoid=()):
  """Who routes() may offer on run['round']; avoid keeps a stretch's planned boss out of its ordinary duels."""
  rd=run['round'];boss=(rd+1)%BOSS_EVERY==0;tutorial=deck_round(run)==0 and not run.get('loop')
  eligible=acts.encounter_opponents(run,deck_round(run),reserved=avoid)
  if acts.opponent_rules(run):
   choices=eligible
  else:
   if tutorial:choices=list(TUTORIAL_OPPONENTS)
   elif rd>=6:choices=[0,1,6,15,17,27]
   elif boss:choices=[0,1,3,4,6,7,11,15,17,27]
   else:choices=list(GAME_DECKS)
   choices+=[i for i in eligible if (i in TIER_EXCLUSIVE_OPPONENTS or i in UC_OPPONENTS or i in EDISON_DUELISTS) and i not in choices]
   choices=[i for i in choices if i in eligible]
  defeated=set(run.get('defeated_opponents',[]))|set(avoid)
  choices=[i for i in choices if i not in defeated and i!=run['character']]
  if len(choices)<5:
   extra=[i for i in eligible if i not in defeated and i!=run['character'] and i not in choices]
   choices+=rng.sample(extra,min(5-len(choices),len(extra)))
  if not choices:choices=[i for i in eligible if i not in defeated and i!=run['character']]
  if not choices and avoid:return route_choices(run,rng)
  if not choices:raise ValueError('All eligible opponents in this journey have been defeated.')
  return choices
 def routes(run,rng=random,exclude=(),avoid_curses=()):
  rd=run['round'];boss=(rd+1)%BOSS_EVERY==0;tutorial=deck_round(run)==0 and not run.get('loop')
  # Next boss preview (2026-11-15): the stretch's boss is rolled when it starts and used when its round arrives.
  import boss_preview
  if acts.later_opponents(run) and not boss_preview.planned(run):
   run['later_opponent_act']=run['act']
  plan=boss_preview.planned(run) if boss else boss_preview.ensure_opponent(run,rng,route_choices)
  if boss and plan and not exclude:run['routes']=[plan['opponent']]
  else:
   choices=route_choices(run,rng,avoid=(plan['opponent'],) if plan and not boss else ())
   alternatives=[i for i in choices if i not in exclude]
   if exclude:
    if not alternatives:raise ValueError('No different eligible opponent remains. Your coins were not spent.')
    choices=alternatives
   run['routes']=rng.sample(choices,min(1 if boss else 5,len(choices)))
  run['opponent']=run['routes'][0]
  if tutorial:run['tutorial_variants']={str(i):TUTORIAL_OPPONENTS[i] for i in run['routes']}
  else:run.pop('tutorial_variants',None)
  import fallen_collectors
  fallen_collectors.add_route(run,rng)
  run['route_rewards']=shop_rewards.route_rewards(run['routes'],rng,storage.profile(),run)
  if acts.active(run):
   run['reward_targets']={}
   run['route_examples']={str(i):acts.preview(g,run,i) for i in run['routes']}
   run['offered_packs']=list(dict.fromkeys(run.get('offered_packs',[])+[r['pack'] for r in run['route_rewards'].values()]))
  count=min(3,(rd+1)//BOSS_EVERY)+3*run.get('loop',0)
  from feedback_update import draw_curses
  if run.get('challenge_level',0)>=6:count=1
  distinct_opening=bool(rd==0 and not run.get('loop') and run.get('act',1)==1 and run.get('challenge_level',0)>=6)
  draw_routes=boss or distinct_opening
  choices=[]
  if boss and plan and not exclude and boss_preview.fits(run,plan.get('curses')):choices=[list(plan['curses'])]
  elif draw_routes:
   for opponent in run['routes']:
    blocked=list(run.get('persistent_curses',[]))
    if distinct_opening:blocked.extend(key for option in choices for key in option)
    choices.append(draw_curses(rng,count,run.get('challenge_level',0),blocked,distinct=distinct_opening,excluded=boss_curse_block(run,opponent)|set(avoid_curses)))
  run['route_curses']={str(i):list(c) for i,c in zip(run['routes'],choices)}
  run['boss_curse']=choices[0][0] if choices and choices[0] else None
  challenge_levels.suppress(run)
  if boss:boss_preview.record(run)
  else:boss_preview.ensure_curses(run,rng,boss_curse_block)
  run['reward_rules']=5
  run['revealed_opponents']=[]
 def new_run(index,rng=random,level=0,variant=0,act_campaign=False,*,cards_only=False):
  level=challenge_levels.validate(index,level)
  reload_tuning()
  if index not in PLAYABLE_IDS or index not in storage.profile()['unlocked']:raise ValueError('This duelist is locked.')
  import character_variants
  char=character_variants.loadout(CHARACTERS,index,variant,storage.profile());signatures=[g.BY_NAME[n]['id'] for n in char['cards']]
  if cards_only and (not act_campaign or any(char.get(k) for k in ('copycat','engine_deck','randomized'))):
   raise ValueError('Choose a duelist who builds their deck from singles and boosters.')
  pack_ids=char.get('starting_packs') if variant and char.get('starting_packs') else starting_packs(index,rng)
  # Ryou Bakura's Fortune's Favorite (user, 2026-11-18): 4 copies of one random character's draft pack, and a starting
  # archetype relic for an archetype in that pack (pack_archetype_relics).
  pack_relics=[]
  if char.get('one_character_packs'):
   choices=[p['id'] for p in PACKS if p['id'].startswith('DRAFT-') and not p.get('home_act') and pack_archetype_relics(p['id'])]
   one=rng.choice(choices);pack_ids=[one]*4;pack_relics=pack_archetype_relics(one)
  duelist=EDISON_DUELISTS.get(index)
  era_run={'act':1,'character':index} if act_campaign or duelist else None
  normal_start=act_campaign and not any(char.get(k) for k in ('copycat','engine_deck','randomized'))
  if act_campaign:
   if cards_only:era_run['cards_only']=True
   pack_seed=rng.getrandbits(64)
   pack_rng=random.Random(pack_seed)
   era_run['pack_seed']=f'{pack_seed:016x}'
   era_run['pack_rotations']=acts.draft_rotations(pack_ids if normal_start else [],pack_rng,duelist,cards_only=cards_only)
  core_ids,starter_ids=acts.starter_list(era_run,pack_ids,pack_rng) if normal_start else ([],[])
  if act_campaign:signatures=[cid for cid in signatures if acts.allows(era_run,cid)]
  if normal_start:pack_ids=core_ids
  # Copycat's Randomizer: its packs come from the run's own randomized cards, made once the run exists (below).
  if char.get('randomized'):random_cards.uninstall()
  for _ in range(0 if char.get('randomized') else 500):
   packs=[open_pack(pack,rng,era_run,personal=normal_start) for pack in pack_ids]
   starter_offer={pid:open_pack(pid,rng,era_run) for pid in starter_ids}
   if normal_start:
    playable=all(sum(min(3,n) for n in Counter(g.card_identity(cid) for cid in signatures+sum(packs,[])+support if not g.is_extra(cid)).values())>=20 for support in starter_offer.values())
    if playable:break
    continue
   counts=Counter(g.card_identity(cid) for cid in signatures+sum(packs,[]) if not g.is_extra(cid))
   if char.get('copycat') or char.get('engine_deck') or (sum(min(3,n) for n in counts.values())>=20 and (char.get('random_packs') or sum(min(3,n) for cid,n in Counter(cid for cid in signatures+sum(packs,[]) if g.normal_starter(cid)).items())>=9)):break
  else:
   if not char.get('randomized'):raise ValueError('This pack could not provide a legal draft. Please try another duelist.')
   packs=[]
  r=dict(version=3,shop_rerolls=0,character=index,lp=8000,gold=40,round=0,stage='draft',pool=signatures+sum(packs,[]),selected=list(range(len(signatures))),guaranteed=signatures,packs=packs,artifacts=[],history=[],shop=[],duel=None,curses=[],boss_cursed=[],boss_rules=3,boss_curse=None,purchased=0)
  if act_campaign:
   r.update(era_run,carried_packs=[],opened_packs=[],offered_packs=[])
   if normal_start:r.update(stage='starter',starter_offer=starter_offer,starter_offer_order=starter_ids)
  r['new_cards_from']=0
  r.update(variant=variant,variant_name=char.get('alternate',{}).get('name') if variant else 'Standard',campaign_rules=4,started_at=time.time(),unlocks_earned=[],stats={},pack_ids=pack_ids)
  if char.get('copycat') or char.get('engine_deck'):r['selected']=[];r['guaranteed']=[];r['stage']='draft'
  if char.get('randomized'):
   # "Randomizing cards" (user, 2026-11-15): the run's cards are made now, and the 4 starting packs come from them.
   random_cards.start_pool(r,rng)
   r['packs']=[random_cards.open_pack(r,rng) for _ in pack_ids];r['pool']=sum(r['packs'],[]);r['selected']=[];r['guaranteed']=[]
  r['challenge_level']=level
  if level>=4:r['lp']=4000
  relic='none' if challenge_levels.player_relics_disabled(r) else char['starting_relic']
  cursed=cursed_relics.approved()
  if relic=='random':relic=archetype_relics.sample([k for k in ARTIFACTS if k not in RETIRED_ARTIFACTS and k not in cursed and k not in relic_fusions.KEYS and (k!='absolute_random' or random_cards.allowed(r))],1,r,rng)[0]
  elif relic=='random_archetype':relic=archetype_relics.sample([k for k in ARTIFACTS if k not in RETIRED_ARTIFACTS and k not in cursed and ART_INFO.get(k,{}).get('effect')=='archetype_stock'],1,r,rng)[0]
  elif relic=='random_pack_archetype':relic=rng.choice(pack_relics) if pack_relics else 'none'
  if relic in (None,'none'):r['artifacts']=[];r['starting_relic']='none'
  else:
   r['artifacts']=[relic];r['starting_relic']=relic
   if relic=='ankh':r['lp']+=2000
   if relic in ('weighted_coins','weighted_dice'):
    import choice_relics
    choice_relics.queue_weight_pick(r,relic)
  ensure_bounty(r,rng)
  if relic=='final_hour' and acts.allows(r,g.BY_NAME['Final Countdown']['id']):r['pool'].append(g.BY_NAME['Final Countdown']['id'])
  routes(r,rng)
  if char.get('copycat'):copy_deck(r,rng)
  if char.get('engine_deck'):engine_deck(r,rng)
  return r
 def opponent_deck(round_index,rng=random,opponent=None,tutorial_variant=0,loop=0):
  # Round 0 is tier 0: the weak tutorial pool, always stupid easy.
  if round_index==0 and not loop:
   from deck_files import read
   n=tutorial_variant%len(encounters.TUTORIALS);result=read('tutorial-'+str(n+1),encounters.TUTORIALS[n])['main'][:]
  else:
   # One exact deck for this opponent and tier. Only draw order changes.
   result=opponent_record(round_index,opponent if opponent is not None else 2,loop)['main'][:]
  rng.shuffle(result);return result
 def run_opponent_record(run,opponent=None):
  from deck_files import read
  opponent=run['opponent'] if opponent is None else opponent
  import fallen_collectors
  fallen=fallen_collectors.opponent(run,opponent)
  if fallen:return acts.filter_deck(g,run,fallen['deck'],opponent)
  curated=acts.returning_record(g,run,opponent)
  if curated:return curated
  rd=deck_round(run)
  if rd==0 and not run.get('loop'):
   n=run.get('tutorial_variants',{}).get(str(opponent),0)%len(encounters.TUTORIALS)
   record=read('tutorial-'+str(n+1),encounters.TUTORIALS[n])
   record=dict(record,extra=[])
  else:record=opponent_record(rd,opponent,run.get('loop',0))
  return acts.filter_deck(g,run,record,opponent)
 g.run_opponent_record=run_opponent_record
 def boss_curse_block(run,opponent):
  """Curses this boss never rolls, judged on the deck it will play (a fallen collector's, in loops)."""
  if run.get('challenge_level',0)>=2:return set()
  from feedback_update import ritual_curse_block
  import fallen_collectors
  fallen=fallen_collectors.opponent(run,opponent)
  try:deck=run_opponent_record(run,opponent)['main'] if acts.active(run) else fallen['deck']['main'] if fallen else opponent_record(deck_round(run),opponent,run.get('loop',0))['main']
  except ValueError:deck=[]
  return ritual_curse_block(deck,run.get('challenge_level',0))
 def copy_deck(run,rng=random):
  if not copies_deck(run):return
  import fallen_collectors
  fallen=fallen_collectors.opponent(run)
  if fallen:
   main=fallen['deck']['main'][:];extra=fallen['deck']['extra'][:]
  else:
   encore=endless.encore_record(run) if run.get('encore_active') else None
   main=encore['main'][:] if encore else opponent_deck(deck_round(run),rng,run['opponent'],run.get('tutorial_variants',{}).get(str(run['opponent']),0),loop=run.get('loop',0))
   extra=encore['extra'][:] if encore else ([] if deck_round(run)==0 and not run.get('loop') else opponent_record(deck_round(run),run['opponent'],run.get('loop',0))['extra'])
  if acts.active(run) and not run.get('encore_active'):
   record=run_opponent_record(run);main=record['main'][:];extra=record['extra'][:]
  signature=g.BY_NAME['Copycat']['id']
  bonus=[signature] if acts.allows(run,signature) else []
  if bonus:
   if main.count(signature)>=3:main.remove(signature)
   if acts.active(run) and not run.get('encore_active') and len(main)>=60:
    main,extra=g.legal_fixed_cards(main,extra)
    if len(main)==60:main.pop()
   main.extend(bonus)
  if not run.get('encore_active'):main,extra=g.legal_fixed_cards(main,extra)
  run['pool']=main+extra+run.get('act_pack_cards',[]);run['selected']=list(range(len(main)+len(extra)));run['guaranteed']=bonus;run['copied_opponent']=run['opponent']
 def engine_deck(run,rng=random):
   if not CHARACTERS[run['character']].get('engine_deck'):return
   if run.get('engine_reward_selected'):return
   # Deck Assembler rolls once; his pool then only grows through victory decks.
   if run.get('variant') and run.get('engine_deck'):return
   import reward_slots
   decks=reward_slots.engine_decks(run)
   choice=rng.choice([d for d in decks if d['name'].startswith('Structure Deck')] if run.get('variant') else decks)
   main=[c for c in choice['cards'] if not g.is_extra(c)];extra=[c for c in choice['cards'] if g.is_extra(c)]
   main,extra=g.legal_fixed_cards(main,extra)
   run['pool']=main+extra+run.get('act_pack_cards',[]);run['selected']=list(range(len(main)+len(extra)));run['guaranteed']=[];run['engine_deck']=choice['id']
   if run.get('variant'):run['assembled_decks']=[choice['id']]
 def owns(run,key):return ar.has(run,key)
 def amount(run,kind):
  if run.get('challenge_level')==-1:return 0
  total=sum(ART_INFO[a]['amount'] for a in run['artifacts'] if ART_INFO[a]['effect']==kind)
  copy=run.get('mirror_copy')
  if copy and copy in ART_INFO and ART_INFO[copy]['effect']==kind:total+=ART_INFO[copy]['amount']
  return total
 def prepare_duel(run,rng=random):
  if run.get('stage') in ('starter','act_transition'):raise ValueError('Choose your boosters before starting the duel.')
  challenge_levels.suppress(run)
  ensure_bounty(run,rng)
  if run.get('reward_slots',{}).get('kind')=='deck' and run['reward_slots'].get('pending'):raise ValueError('Choose your reward deck before starting the duel.')
  cursed_relics.require_choice(run)
  reload_tuning()
  if run['stage']=='shop':run['gold_leaving_shop']=run['gold']
  run.pop('fusion_events',None)
  if copies_deck(run):
   if not run.get('routes'):routes(run,rng)
   if run['opponent'] not in run['routes']:raise ValueError('Choose an available opponent.')
   copy_deck(run,rng)
  if CHARACTERS[run['character']].get('engine_deck'):
   if not run.get('routes'):routes(run,rng)
   if run['opponent'] not in run['routes']:raise ValueError('Choose an available opponent.')
   engine_deck(run,rng)
  error=g.validate(run)
  if error:raise ValueError(error)
  if run['lp']<=0 or (run['round']>=RUN_LENGTH and not run.get('encore_active')):raise ValueError('This run has ended.')
  if not run.get('routes'):routes(run,rng)
  if run['opponent'] not in run['routes']:raise ValueError('Choose an available opponent.')
  number=run['round']+1
  from feedback_update import draw_curses, dedupe_curses, require_type_choice
  require_type_choice(run)
  persistent=run.get('challenge_level',0)>=6
  boss=number%BOSS_EVERY==0 or (persistent and number==1 and not run.get('loop'))
  if boss:
   count=1 if persistent else min(3,number//BOSS_EVERY)+3*run.get('loop',0)
   selected=run.get('route_curses',{}).get(str(run['opponent']))
   if not selected or len(selected)!=count or any(c not in CURSES for c in selected) or selected!=dedupe_curses(selected,run.get('challenge_level',0),per_encounter=True):
    selected=draw_curses(rng,count,run.get('challenge_level',0),run.get('persistent_curses',[]),excluded=boss_curse_block(run,run['opponent']))
    run.setdefault('route_curses',{})[str(run['opponent'])]=selected
   if persistent:
    encounter=str(run.get('loop',0))+':'+str(run['round'])
    if run.get('curse_committed')!=encounter:
     run['persistent_curses']=dedupe_curses(run.get('persistent_curses',[]) + selected[:],run.get('challenge_level',0));run['curse_committed']=encounter
    run['curses']=dedupe_curses(run['persistent_curses'],run.get('challenge_level',0))
   else:run['curses']=dedupe_curses(selected,run.get('challenge_level',0))
   run['boss_curse']=selected[0]
  else:run['curses']=dedupe_curses(run.get('persistent_curses',[]),run.get('challenge_level',0)) if persistent else []
  challenge_levels.suppress(run)
  # Every curse active in this duel, for the run card; finish_duel clears run['curses'] before the timeline is written.
  # Protection Charm lifts one curse for this duel only; persistent curses return with the next one.
  if ar.has(run,'protection_charm') and run['curses'] and 'relic_seal' not in run['curses']:
   run['charmed_curse']=random.Random(f"{run.get('started_at')}:{run.get('loop',0)}:{run['round']}").choice(run['curses']);run['curses'].remove(run['charmed_curse'])
  else:run.pop('charmed_curse',None)
  run['duel_curses']=list(run['curses'])
  lp=challenge_levels.drained_lp(run,run['lp'])
  if 'magic_mirror' in run.get('artifacts',[]):
   # Run-level deck rules and choice relics have nothing to copy for one duel.
   others=[a for a in run['artifacts'] if a not in ('magic_mirror','blank_relic','deck_thinning','cursed_singleton_pact',*ar.CHOICE_RELICS)]
   run['mirror_copy']=rng.choice(others) if others else None
  else:run['mirror_copy']=None
  duel_run=ar.duel_run(run)
  run['mirrored_relics']=passives.mirror_relics(run);mirror=ar.mirror_view(run)
  if duel_run.get('mirror_copy')=='ankh' and ar.can_heal(duel_run,between=True):lp=lp+2000
  if owns(duel_run,'glass_shard'):lp=challenge_levels.drained_lp(run,ART_INFO['glass_shard']['amount'])
  run['golden_hits']=0
  run['first_player']=ar.first(duel_run,0 if rng.random()<0.5 else 1)
  lp=max(1,lp-1000*ar.copies(duel_run,'cursed_wounded_merchant'))
  lp=max(1,lp-amount(mirror,'enemy_lp')+4000*ar.copies(mirror,'cursed_loaded_purse'))
  request=dict(protocol=1,id=uuid.uuid4().hex,lp=lp,round=run['round'],opponent=run['opponent'])
  char=CHARACTERS[run['opponent']];enemy_lp=acts.opponent_lp(run)+run.get('loop',0)*endless.LOOP['lp']-amount(duel_run,'enemy_lp')
  enemy_lp=max(1,enemy_lp+4000*ar.copies(duel_run,'cursed_loaded_purse'))
  if owns(mirror,'glass_shard'):enemy_lp=ART_INFO['glass_shard']['amount']
  enemy_lp=max(1,enemy_lp-1000*ar.copies(mirror,'cursed_wounded_merchant'))
  main_pairs=[(i,run['pool'][i]) for i in sorted(run['selected']) if not g.is_extra(run['pool'][i])]
  extra_pairs=[(i,run['pool'][i]) for i in sorted(run['selected']) if g.is_extra(run['pool'][i])]
  rng.shuffle(main_pairs)
  main=[cid for _,cid in main_pairs];extra=[cid for _,cid in extra_pairs]
  if owns(duel_run,'level_up_relic'):
   level_up=g.BY_NAME['Level Up!']['id']
   if level_up not in main:main.append(level_up)
  if owns(duel_run,'metal_coating') and variant_relics.METALMORPH not in main:main.append(variant_relics.METALMORPH)
  # Gadget Stronghold (2026-11-13), the same way: its script moves the copy to the starting hand.
  from approved_relic_effects import STRONGHOLD
  if owns(duel_run,'gadget_stronghold') and STRONGHOLD not in main:main.append(STRONGHOLD)
  # Ultimate Gate Combination (2026-11-18) likewise hands over Sanga of the Thunder, Kazejin and Suijin.
  if owns(duel_run,'ultimate_gate_combination'):main+=[cid for cid in sorted(GATE_TRIO) if cid not in main]
  mods=run.setdefault('card_mods',{})
  if run.get('faulty'):
   for i,cid in enumerate(run['pool']):
    if str(cid) in run['faulty']:mods.setdefault(str(i),run['faulty'][str(cid)])
   run.pop('faulty',None)
  run['duel_modifications']=[]
  for location,pairs in [('DECK',main_pairs),('EXTRA',extra_pairs)]:
   for sequence,(i,cid) in enumerate(pairs):
    if str(i) in mods:
     a,d=mods[str(i)][:2];card=g.BY_ID[cid]
     run['duel_modifications'].append(dict(location=location,sequence=sequence,atk=max(0,card['atk']+a),defense=max(0,card['defense']+d),race=mods[str(i)][2] if len(mods[str(i)])>2 else int(card['data']['race']),attribute=mods[str(i)][3] if len(mods[str(i)])>3 else card['data']['attribute']))
  # Shuffle both main decks before the engine draws opening hands, on every attempt.
  import fallen_collectors
  fallen=fallen_collectors.opponent(run)
  if acts.active(run) and not run.get('encore_active'):
   record=run_opponent_record(run);enemy=record['main'][:];enemy_extra=record['extra'][:]
   request['opponent_variant_act']=record.get('variant_act')
  elif fallen:
   # A saved Collector encounter owns its deck; it may predate roster restrictions.
   enemy=fallen['deck']['main'][:];enemy_extra=fallen['deck']['extra'][:]
  elif run.get('encore_active'):
   encore=endless.encore_record(run);enemy=encore['main'][:];enemy_extra=encore['extra'][:]
  else:
   enemy=opponent_deck(deck_round(run),rng,run['opponent'],run.get('tutorial_variants',{}).get(str(run['opponent']),0),loop=run.get('loop',0))
   enemy_extra=[] if deck_round(run)==0 and not run.get('loop') else opponent_record(deck_round(run),run['opponent'],run.get('loop',0))['extra']
  rng.shuffle(enemy)
  run['new_cards_from']=len(run['pool'])
  request['enemy_deck']=enemy[:]+enemy_extra[:]
  from feedback_update import opponent_relic
  run['opponent_relic']=opponent_relic(dict(run,opponent_cards=request['enemy_deck']))
  enemy_name=('BOSS: '+char['name']+' - '+' + '.join(CURSES[c][0] for c in run['curses'])) if number%BOSS_EVERY==0 else char['name']
  if fallen:enemy_name='Fallen '+fallen['name']
  if run.get('encore_active'):enemy_name=endless.encore_record(run)['name']
  # The shopkeeper's secret duel (user, 2026-11-18).
  if run.get('secret_challenge')=='relicless':enemy_name='Angry Grandpa'
  hand0=ar.opening(duel_run,1 if owns(duel_run,'rulebook') else 5+amount(duel_run,"opening"))
  hand0=challenge_levels.curse_opening_hand(run,hand0)
  hand1=ar.opening(mirror,1 if owns(duel_run,'rulebook') else 5+amount(mirror,'opening'))
  lua=['-- Shadow Run: native EDOPro campaign.','Debug.SetAIName('+json.dumps(enemy_name)+')','Debug.ReloadFieldBegin(DUEL_MODE_MR1|DUEL_SIMPLE_AI,1)',f'Debug.SetPlayerInfo(0,{lp},{hand0},1)',f'Debug.SetPlayerInfo(1,{enemy_lp},{hand1},1)']
  for p,cards,loc in [(0,main,'LOCATION_DECK'),(0,extra,'LOCATION_EXTRA'),(1,enemy,'LOCATION_DECK'),(1,enemy_extra,'LOCATION_EXTRA')]:
   lua += [f'Debug.AddCard({cid},{p},{p},{loc},0,POS_FACEDOWN_DEFENSE)' for cid in cards]
  # Legacy native result events do not include damage-tracker hint messages.
  lua += ['Debug.ReloadFieldEnd()',passives.script(run,telemetry=False)]
  (g.RUNTIME/'puzzles').mkdir(exist_ok=True)
  (g.RUNTIME/'puzzles/shadow-run.lua').write_text('\n'.join(lua),encoding='utf8')
  (g.RUNTIME/'campaign-result.json').unlink(missing_ok=True)
  tmp=g.RUNTIME/'campaign-request.tmp';tmp.write_text(json.dumps(request),encoding='utf8');tmp.replace(g.RUNTIME/'campaign-request.json')
  run['duel']=request;run['stage']='duel';save(run);return request
 old_rewards=g.rewards
 FINAL_COUNTDOWN_COINS=300
 # Exodia wins (CITYDRIVER, user 2026-11-20): handled like Final Countdown, with a lower floor ("maybe not 300").
 EXODIA_COINS=150
 def rewards(run,events,reason=None):
  tally,_=old_rewards(run,events)
  tally['Artifacts']=amount(run,'gold')
  if amount(run,'interest'):tally['Interest']=min(90,int(run['gold']*amount(run,'interest')/100))
  if amount(run,'lp_loss_coins'):
   losses=sum(1 for e in events if e.get('kind')=='lp_lost')
   if losses:tally['No Pain No Gain']=losses*amount(run,'lp_loss_coins')
  if amount(run,'lean_bonus') and sum(not g.is_extra(c) for c in g.deck(run))==ar.minimum(run):tally['Razor Ledger']=amount(run,'lean_bonus')
  if amount(run,'clutch_bonus') and run['lp']<2000:tally['Phoenix IOU']=amount(run,'clutch_bonus')
  if owns(run,'bottomless_purse'):tally['Bottomless Purse']=(80+(80 if (run['round']+1)%BOSS_EVERY==0 else 0))*ar.copies(run,'bottomless_purse')
  if owns(run,'gold_sarcophagus'):tally["Pharaoh's Hoard"]=50*ar.copies(run,'gold_sarcophagus')
  if owns(run,'sacred_phoenix') and any(e.get('kind')=='relic_used' and e.get('relic')=='phoenix_rebirth' for e in events):tally['Sacred Phoenix']=40
  if owns(run,'golden_sleeve'):
   from golden_cards import choices
   hits=sum(min(5,sum(1 for e in events if e.get('kind') in ('summon','set','activate') and e.get('card')==cid)) for cid in choices(run))
   if hits:tally['Golden Card']=hits*10
  if owns(run,'underdog_clause'):
   pups=0
   for _cid in g.deck(run):
    _c=g.BY_ID.get(_cid)
    if _c and _c['data']['type']&1 and _c['level']<=3:pups+=1
   if pups:tally["Underdog's Clause"]=pups*amount(run,'underdog_gold')
  tally.update(ar.rewards(run,events,(run['round']+1)%BOSS_EVERY==0))
  # Deck-out wins (user, 2026-11-13): stall decks keep a third of the duel's coins whatever the slow duel penalty says.
  # The penalty line stays as it was; 'Deck-out win' gives back what it took beyond two thirds of the earnings.
  if reason is None:reason=next((e.get('winReason') for e in events if e.get('kind')=='sleeve_metrics'),None)
  if reason==2 and tally.get('Slow duel',0)<0:
   tally.pop('Victory minimum',None)
   earned=sum(v for k,v in tally.items() if k!='Slow duel' and v>0)
   back=max(0,-(earned-earned//3)-tally['Slow duel'])
   if back:tally['Deck-out win']=back
   if sum(tally.values())<30:tally['Victory minimum']=30-sum(tally.values())
  # Final Countdown (0x11, user 2026-11-18) and Exodia (0x10, user 2026-11-20) wins: no slow duel penalty, and at least
  # their floor after every deduction (the line 'Final Countdown win' / 'Exodia win' tops the total up, below).
  card_win={0x11:('Final Countdown win',FINAL_COUNTDOWN_COINS),0x10:('Exodia win',EXODIA_COINS)}.get(reason)
  if card_win:tally.pop('Slow duel',None);tally.pop('Victory minimum',None)
  total=sum(tally.values())
  if total>400:tally['Payout cap']=400-total;total=400
  if owns(run,'glass_shard'):
   # Tripled since 2026-11-16 (balance picks); a Magic Mirror copy multiplies again.
   factor=int(ART_INFO['glass_shard'].get('parameters',{}).get('coins',3))
   multiplier=factor*factor if 'glass_shard' in run['artifacts'] and run.get('mirror_copy')=='glass_shard' else factor
   tally['Glass Shard']=total*(multiplier-1);total*=multiplier
  if ar.has(run,'cursed_glass_treasury'):
   bonus=int(total*((1.25**ar.copies(run,'cursed_glass_treasury'))-1));tally['Glass Treasury']=bonus;total+=bonus
  if run.get('challenge_level',0)>=3:
   reduced=total*3//4;tally['Challenge level penalty']=reduced-total;total=reduced
  if card_win and total<card_win[1]:tally[card_win[0]]=card_win[1]-total;total=card_win[1]
  bonus=custom_cards.coins(events)
  if bonus:tally['Ancient Treasure']=bonus;total+=bonus
  bonus=variant_relics.coins(run,events)
  if bonus:tally['Fusion Dividend']=bonus;total+=bonus
  return {k:v for k,v in tally.items() if v},total
 def update_profile(run,won=False,duel_progress=None):
  import achievement_model,character_variants,character_progression
  p=storage.profile();previous={x['id'] for x in achievement_model.entries(p) if x['done']}
  had_variant=character_variants.unlocked(p,run['character'])
  p['max_gold']=max(p['max_gold'],run['gold']);p['max_bought']=max(p['max_bought'],run.get('purchased',0));p['max_artifacts']=max(p['max_artifacts'],len(run['artifacts']))
  if won:p['victories']+=1
  # Hidden coin feats earned (user, 2026-11-20): from then on the shop Coin scorecard lists them.
  import duel_rewards
  earned=run.get('last_rewards') or {}
  feats=sorted(set(p.get('secret_coin_feats',[]))|{k for k,label in duel_rewards.SECRET.items() if label in earned})
  if feats:p['secret_coin_feats']=feats
  # Fused relics stay out of the collection until this player has made one.
  found=sorted(set(p.get('fused_relics',[]))|{a for a in run.get('artifacts',[]) if a in relic_fusions.KEYS})
  if found:p['fused_relics']=found
  if run['stage']=='complete' and not run.get('profile_complete') and not run.get('secret_challenge'):
   challenge_levels.award(p,run)
   p['highest_challenge_level']=max(challenge_levels.highest(p,i) for i in PLAYABLE_IDS)
   p['wins']+=1;p['won_as']=list(set(p['won_as']+[run['character']]));run['profile_complete']=True
  # The end screen celebrates the run that unlocked the second variant (Challenge LVL 2, or a full LVL -1 run).
  if not had_variant and str(run['character']) in character_variants.VARIANTS and run['stage']=='complete' and (character_variants.unlocked(p,run['character']) or (run.get('challenge_level')==-1 and run.get('round',0)>=9)):run['variant_unlocked']=True
  unlock_act=character_progression.observe_unlocks(p,run,won,duel_progress)
  character_progression.observe(p,run)
  unlocked=set(p['unlocked'])|character_progression.STARTERS
  for i in PLAYABLE_IDS:
   if i in unlocked:continue
   act,_,target,_=character_progression.rule(i)
   if (i in character_progression.SPECIAL or act==unlock_act) and character_progression.value(p,i)>=target:unlocked.add(i)
  run['unlocks_earned']=sorted(set(run.get('unlocks_earned',[]))|(unlocked-set(p['unlocked'])))
  p['unlocked']=sorted(unlocked);unlocks.award(p,run,run.get('opponent') if won else None)
  notices=[dict(id=x['id'],name=x['name'],reward=x['reward']) for x in achievement_model.entries(p) if x['done'] and x['id'] not in previous and not x['id'].startswith('sleeve:')]
  p.setdefault('achievement_notices',[]).extend(notices)
  storage.write(storage.ROOT/'profile.json',p)
 def unlock_rule(i):
  from character_progression import rule
  return rule(i)[1:3]
 def unlock_text(i):
  from character_progression import rule
  return rule(i)[3]
 def finish_duel(run,result,rng=random):
  if result.get('protocol')!=1 or not run.get('duel') or result.get('id')!=run['duel']['id']:raise ValueError('Duel result does not belong to this run.')
  if run['stage']!='duel':raise ValueError('Result already processed.')
  minimum_before=ar.minimum(run)
  run['new_cards_from']=len(run['pool'])
  run['last_deck_minimum_increase']=0
  duel_number=run['round']+1
  duel_opponent=run.get('duel',{}).get('opponent',run['opponent'])
  variant_act=acts.duel_variant(g,run)
  boss=duel_number%BOSS_EVERY==0
  run['lp']=max(0,int(result['lp']));won=result['winner']==0 and run['lp']>0
  # Solo duels report the save itself (passives.py hint 900000001). Only Tag duels, whose relic scripts carry no
  # such signal, still treat a win at 1,000 LP or less as the save; a plain low-LP win must not spend it.
  saved=any(e.get('kind')=='relic_used' and e.get('relic')=='phoenix_rebirth' for e in result.get('events',[]))
  if not saved and result.get('phoenix_signal') is False:saved=result.get('winner')==0 and run['lp']<=1000
  if 'relic_seal' not in run.get('curses',[]) and 'phoenix_rebirth' in run.get('artifacts',[]) and saved:
   run['artifacts']=[a for a in run['artifacts'] if a!='phoenix_rebirth'];run['phoenix_spent']=True
  import character_progression
  duel_progress=character_progression.duel(g,run,result,won,boss)
  run['ritual_scar_count']=run.get('ritual_scar_count',0)+sum(e.get('kind')=='ritual_scar' for e in result.get('events',[]))
  run['last_rewards']={};run['last_gold']=0
  run['last_boss_heal']=0
  if 'bounty_list' in run.get('artifacts',[]):ensure_bounty(run,rng)
  active_bounty=dict(run.get('bounty_objective') or {}) if 'bounty_list' in run.get('artifacts',[]) else None
  run['shop_rerolls']=0
  # Curses end with this encounter, including defeats and the final boss.
  run['curses']=run.get('persistent_curses',[])[:] if run.get('challenge_level',0)>=6 else [];run['boss_curse']=None
  if not won:
   import loss_reason
   run['stage']='gameover';run['loss']=loss_reason.describe(result,g.BY_ID)
   bonus=custom_cards.coins(result.get('events',[]))
   if bonus:run['last_rewards']['Ancient Treasure']=bonus;run['last_gold']=bonus;run['gold']+=bonus
   bonus=variant_relics.coins(run,result.get('events',[]))
   if bonus:run['last_rewards']['Fusion Dividend']=bonus;run['last_gold']+=bonus;run['gold']+=bonus
  else:
   defeated_deck=run['duel'].get('enemy_deck') or opponent_deck(deck_round(run),rng,run['opponent'],run.get('tutorial_variants',{}).get(str(run['opponent']),0),loop=run.get('loop',0))
   defeated_deck=[] if copies_deck(run) else [cid for cid in defeated_deck if cid not in custom_cards.IDS and acts.allows(run,cid)]
   wanted=run.get('reward_target')
   if wanted not in defeated_deck:wanted=None
   # A custom-only test/imported deck has no eligible post-duel card reward.
   reward_start=len(run['pool'])
   available=defeated_deck[:]
   if wanted is not None:available.remove(wanted)
   chosen=[] if wanted is None else [wanted]
   run['last_reward_cards']=chosen+rng.sample(available,min((5 if boss else 1)-len(chosen),len(available)));run['last_reward_card']=next(iter(run['last_reward_cards']),None);run['pool'].extend(run['last_reward_cards'])
   run['defeated_opponents']=sorted(set(run.get('defeated_opponents',[]))|{duel_opponent})
   coins_before_rewards=run['gold']
   run['last_rewards'],gold=rewards(run,result.get('events',[]),int(result.get('reason',0) or 0));run['last_gold']=gold;run['gold']+=gold
   run['shop_reward']=run.get('route_rewards',{}).get(str(run['opponent']),shop_rewards.reward_for(run['opponent']));run['bias']=run['shop_reward']['key'];run['round']+=0 if run.get('encore_active') else 1
   if boss:run['last_deck_minimum_increase']=max(0,ar.minimum(run)-minimum_before)
   cap=(4000 if run.get('challenge_level',0)>=4 else 8000)+2000*ar.copies(run,'ankh');overflow=0
   if boss and ar.can_heal(run,between=True):
    healed=max(0,min(int(2000*ar.heal_scale(run)),cap-run['lp']));run['lp']+=healed;run['last_boss_heal']=healed;overflow=2000-healed
   heal=(amount(run,'victory_heal')+amount(run,'shop_heal')+(coins_before_rewards//10)*amount(run,'coin_heal')) if ar.can_heal(run,between=True) else 0
   # Ring of Defense: the LP the player's own cards took during this Duel (approved_relics.self_lp_lost).
   if ar.can_heal(run,between=True):heal+=ar.self_lp_lost(run,result.get('events',[]))
   heal=int(heal*ar.heal_scale(run))
   # Silver Chalice: all post-duel healing past the limit (boss, relic and coin healing) is not lost; every
   # 100 LP over becomes 3 coins.
   overflow+=max(0,run['lp']+heal-max(cap,run['lp']))
   run['lp']=max(run['lp'],min(cap,run['lp']+heal))
   if ar.has(run,'chalice') and overflow>=100:
    coins=3*(overflow//100);run['gold']+=coins;run['last_gold']=run.get('last_gold',0)+coins;run['last_rewards']['Silver Chalice']=run['last_rewards'].get('Silver Chalice',0)+coins
    stats=run.setdefault('stats',{});stats['coins_earned']=stats.get('coins_earned',0)+coins
   for _ in range(int(amount(run,'reward_card')) if defeated_deck and not copies_deck(run) and not CHARACTERS[run['character']].get('engine_deck') else 0):
    bonus=rng.choice(defeated_deck);run['pool'].append(bonus);run['last_reward_cards'].append(bonus)
   for _ in range(2*ar.copies(run,'cursed_collectors_burden') if defeated_deck else 0):
    bonus=rng.choice(defeated_deck);run['pool'].append(bonus);run['last_reward_cards'].append(bonus)
   import reward_slots
   if CHARACTERS[run['character']].get('engine_deck'):
    del run['pool'][reward_start:]
    reward_slots.prepare_decks(run,1+int(amount(run,'reward_card'))+2*ar.copies(run,'cursed_collectors_burden'),rng)
   else:reward_slots.prepare(run,defeated_deck,reward_start)
   # Absolute Random: a free Random Pack per copy, after the reward cards; the client opens it (run['free_packs']).
   run['free_packs']=random_cards.free_pack(run,rng) if ar.has(run,'absolute_random') and not copies_deck(run) else []
   if run.get('encore_active'):run.update(encore_active=False,encore_won=True)
   boundary=acts.active(run) and acts.era(run)<len(acts.ACTS) and run['round']==acts.ACTS[acts.era(run)-1]['duels']
   run['stage']='act_transition' if boundary else 'complete' if run['round']==RUN_LENGTH or run.get('secret_challenge') else 'shop'
   if boundary:
    run['act_transition']=acts.transition_offer(run,rng)
    cursed_relics.create_offer(run,rng)
   endless.mark_final(run)
   # Award collection progress before generating this victory's shop.
   update_profile(run,True,duel_progress)
   if run['stage']=='shop':
    routes(run,rng)
    if not boss:restock(run,rng)
  if active_bounty and bounty_complete(active_bounty,result.get('events',[]),g.BY_ID):
   reward=max(50,min(120,int(active_bounty.get('reward',50))))
   run['last_rewards']['Bounty List']=reward
   run['last_gold']+=reward
   run['gold']+=reward
   run['last_bounty']={'id':active_bounty.get('id'),'title':active_bounty.get('title'),'completed':True,'reward':reward}
  elif active_bounty:
   run['last_bounty']={'id':active_bounty.get('id'),'title':active_bounty.get('title'),'completed':False,'reward':0}
  if run['stage']=='shop' and 'bounty_list' in run.get('artifacts',[]):ensure_bounty(run,rng,force=True)
  elif 'bounty_list' not in run.get('artifacts',[]):run.pop('bounty_objective',None)
  if 'blank_relic' in run.get('artifacts',[]):
   _attrs={}
   # Attribute Surgery relics make every monster those Attributes (Discord, Nov 15: Blank Relic used to count the
   # printed ones), so with any of them owned each monster counts for each Surgery Attribute instead.
   _surgery=[a[len('attribute_'):].upper() for a in run.get('artifacts',[]) if a in ('attribute_light','attribute_dark','attribute_fire','attribute_water','attribute_wind','attribute_earth')]
   for _cid in g.deck(run):
    _c=g.BY_ID.get(_cid)
    if not (_c and _c['data']['type']&1):continue
    for _a in (dict.fromkeys(_surgery) if _surgery else [_c.get('attribute')] if _c.get('attribute') else []):_attrs[_a]=_attrs.get(_a,0)+1
   _orb={'LIGHT':'light','DARK':'dark','FIRE':'ember','WATER':'tide','WIND':'gale','EARTH':'earth'}.get(max(_attrs,key=_attrs.get) if _attrs else None)
   _new=_orb or 'earth'
   run['artifacts']=[_new if a=='blank_relic' else a for a in run['artifacts']];run['blank_became']=_new
   relic_fusions.fuse(run)
  stats=run.setdefault('stats', {})
  stats['coins_earned']=stats.get('coins_earned',0)+run['last_gold']
  if boss and won:stats['bosses_defeated']=stats.get('bosses_defeated',0)+1
  # Flawless needs a full record, so only runs counted from their first duel get this stat.
  if not run.get('timeline'):stats.setdefault('damage_taken',0)
  for event in result.get('events',[]):
   key={'summon':'monsters_summoned','activate':'cards_activated','attack':'attacks_declared','damage':'damage_dealt','damage_taken':'damage_taken'}.get(event.get('kind'))
   if key:stats[key]=stats.get(key,0)+(event.get('amount',0) if key in ('damage_dealt','damage_taken') else 1)
  run['personal_bests']=[]
  if won:
   # A first win only sets the records: there is nothing to beat yet.
   p=storage.profile();hit=max([e.get('amount',0) for e in result.get('events',[]) if e.get('kind')=='damage'],default=0)
   for key,label,value in (('best_payout','New best payout!',run['last_gold']),('best_hit','New biggest hit!',hit)):
    if value>p.get(key,0):
     if p.get(key):run['personal_bests'].append(label)
     p[key]=value
   storage.write(storage.ROOT/'profile.json',p)
  if run['stage'] in ('complete','gameover'):run['finished_at']=time.time()
  if ar.has(run,'cursed_ominous_clock'):run['clock_turns']=run.get('clock_turns',0)+int(next((e.get('turns',0) for e in result.get('events',[]) if e.get('kind')=='duel_metrics'),0) or 0)
  # Magic Mirror copies a relic for one Duel only: once its rewards are paid, the copy ends, so a copied stat relic
  # no longer boosts cards in the shop (Discord 2026-11-12, Kzulu). The next Duel picks a new copy.
  run['mirror_copy']=None
  run.setdefault('timeline',[]).append(dict(duel=duel_number,loop=run.get('loop',0)+1,opponent=duel_opponent,won=won,lp_before_healing=int(result.get('lp',0)),lp_after_healing=run['lp'],curses=list(run.get('duel_curses') or []),coins=run.get('last_gold',0),turns=next((e.get('turns',0) for e in result.get('events',[]) if e.get('kind')=='duel_metrics'),0)))
  run['last_healing']={'before':int(result.get('lp',0)),'after':run['lp']}
  if acts.active(run):run['timeline'][-1]['act']=acts.era(run)
  if variant_act:run['timeline'][-1]['opponent_variant_act']=variant_act
  run['history'].append(result)
  if not won:update_profile(run,duel_progress=duel_progress)
  if won and boss and run['stage']=='shop':
   cursed_relics.create_offer(run,rng)
   if cursed_relics.pending(run):run['shop']=[]
   else:restock(run,rng)
  save(run)
 def ensure_shop_packs(run,rng=random):
  if run.get('stage')!='shop' or copies_deck(run) or CHARACTERS[run['character']].get('engine_deck'):return
  stock=[item for item in run.get('shop',[]) if item['kind']=='pack']
  current=[item['id'] for item in stock]
  count=shop_pack_count(run)-len(current)
  if count<=0:return acts.reserve_shop_packs(run,stock)
  profile=storage.profile()
  rotation=acts.rotation(run,ar.has(run,'duelist_catalogue'))
  options=[p['id'] for p in (PACK_BY_ID[pid] for pid in rotation) if (acts.consolidates(run) or not p.get('draft_only') or p['id'] in run.get('carried_packs',[]) or ar.has(run,'duelist_catalogue')) and p['id'] not in current and shop_rewards.pack_offered(p,rng) and unlocks.available('pack',p['id'],profile)]
  # Copycat's Randomizer sells Random Packs only.
  if random_cards.has_pool(run):options=[random_cards.RANDOM_PACK]*count
  price=ar.price(run,'pack',max(1,round(35*max(0,1-amount(run,'discount')/100))))
  additions=options if random_cards.has_pool(run) else rng.sample(options,min(count,len(options)))
  new_items=[dict(kind='pack',id=pid,price=price,sold=False,opponent_pack=False) for pid in additions]
  run['shop'].extend(new_items)
  changed=acts.reserve_shop_packs(run,stock+new_items)
  if acts.active(run) and new_items:acts.record_shop_packs(run,new_items)
  return changed or bool(new_items)
 def restock(run,rng=random,general_stock=False,spend=0):
  import payment
  challenge_levels.suppress(run)
  reload_tuning()
  shop_rewards.normalize_run(run)
  profile=storage.profile();eligible=[c for c in g.CARDS if acts.allows(run,c['id']) and unlocks.card_allowed(c,profile)]
  removal_pool=[c for c in eligible if shop_rewards.removes_backrow(c)]
  removal=rng.choices(removal_pool,weights=[card_rarity.weight(c['id']) for c in removal_pool],k=1)[0]
  eligible=[c for c in eligible if c['id']!=removal['id']]
  bias=run.get('bias','');preferred=[c for c in eligible if shop_rewards.matches(c,bias)]
  like=set();_arts=set(run.get('artifacts',[]))|{run.get('mirror_copy')}
  # Legendary Shackles likewise grants its own slot below.
  # Toon World now grants a separate guaranteed slot instead of weighting general stock.
  def stock_sample(cards,count,affinity=None,focus=''):
   # General stock uses the run's deck weighting (relic_affinity.card_multipliers, 2026-11-13); featured stock keeps its theme.
   boost=relic_affinity.card_multipliers(cards,run) if affinity else {}
   return sorted(cards,key=lambda c:rng.random()**(1/((4 if c['id'] in like else 1)*card_rarity.weight(c['id'])*boost.get(c['id'],1.0)*shop_rewards.focus_weight(c,focus))),reverse=True)[:count]
  themed=[c for c in eligible if c['id'] not in custom_cards.IDS]
  pool=preferred or themed
  if general_stock:
   top=stock_sample(eligible,5,affinity=True)
  elif run.get('history_mode')=='tag' and len(run.get('tag_shop_rewards',[]))==2:
   top=shop_rewards.tag_featured(themed+[removal],run['tag_shop_rewards'],rng)
  else:
   top=stock_sample(pool,min(5,len(pool)),focus=bias)
   top+=stock_sample([c for c in themed if c not in top],5-len(top))
  # Exodia always shows at least one Forbidden One piece in its featured stock.
  tag_rewards=run.get('tag_shop_rewards',[])
  if 'exodia' in {bias}|{r['key'] for r in tag_rewards}:
   slots=None
   if len(tag_rewards)==2:
    slots=[]
    if tag_rewards[0]['key']=='exodia':slots+=[0,1,2]
    if tag_rewards[1]['key']=='exodia':slots+=[3,4]
   top=shop_rewards.guarantee_exodia(top,eligible,rng,slots)
  remaining=[c for c in eligible if c not in top]
  rest=stock_sample(remaining,4,affinity=True)
  lens_count=ar.copies(run,'prospector_lens')
  if lens_count:
   # The same cards the shop shows with the ultra rare finish (shop-ultra.js).
   is_ultra=lambda c:c['id'] in card_rarity.ULTRA or any(str(printing.get('rarity',''))=='Ultra Rare' for printing in c.get('sets',[]))
   ultra_pool=[c for c in eligible if is_ultra(c)]
   ultra_bonus=stock_sample([c for c in ultra_pool if c not in top and c not in rest],lens_count)
   while len(ultra_bonus)<lens_count and ultra_pool:
    ultra_bonus.append(rng.choice(ultra_pool))
   rest.extend(ultra_bonus)
  rest.append(removal)
  singles=top+rest
  # Bonus stock is additional to the ten normal singles and refreshes on rerolls.
  for relic,bonus in [('archfiend_contract',[c for c in eligible if 'archfiend' in c['name'].lower() or any(int(code)&0xfff==0x45 for code in c.get('data',{}).get('setcodes',[]))] if 'archfiend_contract' in _arts else []),('toon_world',[c for c in eligible if 'toon' in c['name'].lower()] if 'toon_world' in _arts else []),('legendary_shackles',shackles_stock(run,eligible+[removal]))]:
   if relic in _arts and bonus:singles.append(rng.choice(bonus))
  owned=[g.BY_ID[cid] for cid in set(run.get('pool',[])) if cid in g.BY_ID]
  for relic in sorted(archetype_relics.NEW_IDS & _arts):
   bonus=[c for c in eligible+[removal] if archetype_relics.matches(relic,c) and (relic!='fusion_chamber' or archetype_relics.fusion_offerable(c,owned))]
   if bonus:singles.append(rng.choice(bonus))
  items=[dict(kind='single',id=c['id'],price=15+(10 if c['level']>=5 else 0),sold=False) for c in singles]
  # Copycat's Randomizer (user, 2026-11-15): every single is one of the run's randomized cards, sold with the cards
  # it needs (a Ritual Monster comes with its Ritual Spell).
  randomized_shop=random_cards.has_pool(run)
  if randomized_shop:
   items=[]
   for bundle in random_cards.shop_singles(run,len(singles),rng):
    c=g.BY_ID[bundle[0]];item=dict(kind='single',id=bundle[0],price=15+(10 if c['level']>=5 else 0),sold=False)
    if len(bundle)>1:item['bundle']=bundle
    items.append(item)
  def usable(pid):
   # Old shops/routes can predate progression; an unlocked early pack is the fallback.
   if acts.active(run):
    if acts.consolidates(run):pid=acts.offer_id(pid)
    return pid if acts.shop_pack_available(run,pid) else acts.rotation(run)[0]
   return 'EN-LOB' if PACK_BY_ID.get(pid,{}).get('draft_only') or not unlocks.available('pack',pid,profile) else pid
  tied_ids=[usable(run.get('shop_reward',shop_rewards.reward_for(run['opponent']))['pack'])]
  if run.get('history_mode')=='tag' and len(tag_rewards)==2:
   # Each seat chose an opponent for its guaranteed pack; the shared shop offers both.
   tied_ids=[]
   for reward in tag_rewards:
    pid=usable(reward.get('pack','EN-LOB'))
    if pid not in tied_ids:tied_ids.append(pid)
  pack_count=shop_pack_count(run)
  rotation=acts.rotation(run,ar.has(run,'duelist_catalogue'))
  pack_pool=[p['id'] for p in (PACK_BY_ID[pid] for pid in rotation) if (acts.consolidates(run) or not p.get('draft_only') or p['id'] in run.get('carried_packs',[]) or ar.has(run,'duelist_catalogue')) and p['id'] not in tied_ids and shop_rewards.pack_offered(p,rng) and unlocks.available('pack',p['id'],profile)]
  others=rng.sample(pack_pool,min(len(pack_pool),pack_count-len(tied_ids)))
  pack_ids=tied_ids+others
  personal=CHARACTERS[run.get('shop_pack_character',run['character'])]['pack']
  # Keep the original stock rule for modes outside the three-act solo campaign.
  if not acts.active(run) and (not general_stock or ar.has(run,'morphing_jar_2')) and len(pack_ids)>2 and personal in rotation and personal in PACK_BY_ID and not (len(tied_ids)>1 and personal in tied_ids) and not (copies_deck(run) or CHARACTERS[run['character']].get('engine_deck')):pack_ids[2]=personal
  # The slots after the character pack (Booster Shelf, Tag's extra packs) never repeat a pack already on the shelf.
  for n in range(3,len(pack_ids)):
   if pack_ids[n] in pack_ids[:n]:
    spare=[p for p in pack_pool if p not in pack_ids]
    if spare:pack_ids[n]=rng.choice(spare)
  if randomized_shop:pack_ids=[random_cards.RANDOM_PACK]*len(pack_ids)
  # Elsewhere a Random Pack sometimes takes one of the random pack slots. Tag too since 2026-11-16: its cards come from
  # seeds both devices share (random_cards.tag_pack).
  # It takes the second booster slot only, never the guaranteed pack or the character pack in the last slot (user, 2026-11-16:
  # it replaced the character booster).
  elif not run.get('cards_only') and not fixed_deck(run) and not CHARACTERS[run['character']].get('engine_deck') and len(tied_ids)==1 and len(pack_ids)>=3 and random_cards.allowed(run) and rng.random()<random_cards.SHOP_CHANCE:
   pack_ids[1]=random_cards.RANDOM_PACK
  if acts.active(run) and not randomized_shop:
   pack_ids=acts.distinct_shop_packs(pack_ids,len(tied_ids),pack_pool,rng)
  boosters=[dict(kind='pack',id=p,price=35,sold=False,opponent_pack=(n<len(tied_ids))) for n,p in enumerate(pack_ids)]
  if acts.active(run) and not randomized_shop:
   acts.reserve_shop_packs(run,boosters)
   acts.record_shop_packs(run,boosters)
  items += boosters
  pre=json.loads((g.ROOT/'data/preconstructed.json').read_text(encoding='utf8'))
  chance=min(pre['max_chance'],pre['base_chance']+max(0,run.get('gold_leaving_shop',0))*pre['chance_per_gold'])
  decks=[d for d in pre['decks'] if all(acts.allows(run,cid) for cid in d['cards'])]
  if decks and not run.get('cards_only') and not copies_deck(run) and not CHARACTERS[run['character']].get('engine_deck') and rng.random()<chance:
   choice=rng.choice(decks)
   # A starter deck the player cannot pay for is not offered (Discord via the user, 2026-11-19: runs felt decided by
   # whether a deck showed up when it was affordable). The roll still happens, so no other odds or later draws move,
   # and nothing takes its place. The check uses the deck's final price (discounts and price relics below) and the
   # coins (LP with Blood Toll) left once `spend` (a reroll's price, charged after the new stock) is paid. In Tag the
   # host's run rolls the shared shop and holds the team's shared coins, which both carts are paid from.
   deck_price=ar.price(run,'deck',max(1,round(pre['price']*max(0,1-amount(run,'discount')/100))))
   # A run with no purse yet (bare test or legacy runs) keeps the old behaviour and is offered the deck.
   if 'gold' not in run and not payment.in_lp(run) or payment.can_pay(run,deck_price+max(0,int(spend or 0))):
    items.append(dict(kind='deck',id=choice['id'],name=choice['name'],art=choice['art'],cards=choice['cards'][:],price=pre['price'],sold=False))
  cursed=cursed_relics.approved()
  import choice_relics
  # How rare a relic is lives in archetype_relics.RARITY (was a coin flip here before 2026-11-13).
  available=[a for a in ARTIFACTS if shop_relic_eligible(run,a) and a not in RETIRED_ARTIFACTS and a not in cursed and (a not in run['artifacts'] or a=='golden_sleeve')]
  # The chosen category favours its relics after a duel; rerolls use normal weights.
  favored=frozenset() if general_stock else shop_rewards.category_relics(bias)
  count=min(3+amount(run,'extra_artifact')+2*ar.copies(run,'cursed_rusted_compass')+3*ar.copies(run,'grand_bazaar'),len(available))
  # Two weighted relic slots, then random ones (archetype_relics.shop_sample).
  modifier=max(0,1-amount(run,'discount')/100)
  archetype_relics.note_skipped(run,run.get('shop'))
  # Locked relics (user, 2026-11-13) stay through rerolls and into the next shop until bought or unlocked. A relic that can
  # no longer be offered (owned, fused away) drops its lock; they take relic slots first, the rest are rolled as usual.
  kept=[a for a in dict.fromkeys(run.get('relic_locks') or []) if a in available][:count]
  run['relic_locks']=kept
  prices={a:ar.price(run,'artifact',max(1,round(ARTIFACTS[a][1]*modifier))) for a in available}
  chosen=kept+archetype_relics.shop_sample([a for a in available if a not in kept],count-len(kept),run,rng,favored,shop_rewards.CATEGORY_RELIC_BOOST,prices)
  items += [dict(kind='artifact',id=a,price=ARTIFACTS[a][1],sold=False) for a in chosen]
  for item in items:
   item['price']=max(1,round(item['price']*modifier))
  for item in items:item['price']=ar.price(run,item['kind'],item['price'])
  run['shop']=items
  # Cursed Restock: one purchase per stock, so a new stock opens the shop again.
  run.pop('restock_bought',None)
  relic_fusions.greed_free_relic(run,rng)
  challenge_levels.suppress(run)
 def reroll_price(run):
  if ar.free_use(run,'dice_jar','shop') or ar.restock_free_left(run)>0:return 0
  count=max(0,int(run.get('shop_rerolls',0) or 0))
  return [10,20,40,60,100,150][count] if count<6 else 200+50*(count-6)
 def lock_relic(run,index):
  if run.get('cards_only'):raise ValueError('Relics are disabled in this run.')
  """Toggle the lock on a relic in stock: locked relics survive rerolls and carry into the next shop (2026-11-13)."""
  if run.get('stage')!='shop':raise ValueError('Shop is closed.')
  shop=run.get('shop',[]);index=int(index)
  if not 0<=index<len(shop) or shop[index].get('kind')!='artifact' or shop[index].get('sold'):raise ValueError('Only relics in stock can be locked.')
  locks=run.setdefault('relic_locks',[]);key=shop[index]['id']
  if key in locks:locks.remove(key)
  else:locks.append(key)
  return {'locked':key in locks}
 def reroll_shop(run,rng=random):
  cursed_relics.require_choice(run)
  if run.get('stage')!='shop':raise ValueError('Shop is closed.')
  if run.get('challenge_level')==-1 and run.get('history_mode')!='tag' and (copies_deck(run) or CHARACTERS[run['character']].get('engine_deck')):raise ValueError('There is no purchasable stock to reroll at LVL -1.')
  price=reroll_price(run)
  import payment
  if not payment.can_pay(run,price):payment.pay(run,price,'a reroll')
  # Rerolls replace the encounter's featured singles with general stock.
  # Generate first so a failed restock cannot charge the player.
  restock(run,rng,general_stock=True,spend=price)
  payment.pay(run,price,'a reroll')
  run['sleeve_rerolls']=int(run.get('sleeve_rerolls',0) or 0)+1  # Morphing Jar sleeve (sleeve_progress.py)
  if price==0 and ar.free_use(run,'dice_jar','shop'):ar.use_free(run,'shop')
  elif price==0:ar.use_restock_free(run)
  else:run['shop_rerolls']=int(run.get('shop_rerolls',0) or 0)+1
  return price
 def sell_relic(run,key):
  if run.get('cards_only'):raise ValueError('Relics are disabled in this run.')
  cursed_relics.require_choice(run)
  if run.get('stage')!='shop':raise ValueError('Relics can only be sold in the shop.')
  if key not in ARTIFACTS or key not in run.get('artifacts',[]):raise ValueError('You do not own that relic.')
  if key in run.get('cursed_artifacts',[]) or key in cursed_relics.approved():raise ValueError('Shadow relics cannot be sold.')
  if key=='broken_limiter' and run['artifacts'].count(key)==1:
   counts=Counter(g.limit_identity(run['pool'][i]) for i in run.get('selected',[]))
   if max(counts.values(),default=0)>3:raise ValueError('Remove extra copies from your deck before selling Broken Limiter.')
  price=ARTIFACTS[key][1]//2
  run['artifacts'].remove(key);run['gold']+=price
  if key=='bounty_list':run.pop('bounty_objective',None)
  if key=='dna_rewrite' and key not in run['artifacts']:run.pop('monster_type',None)
  if key=='name_changer' and run.get('name_changes'):run['name_changes'].pop()
  if key in ('weighted_coins','weighted_dice'):
   import choice_relics
   choice_relics.clear_weight(run,key)
  stats=run.setdefault('stats',{});stats['coins_earned']=stats.get('coins_earned',0)+price
  save(run)
  return dict(relic=key,coins=price,gold=run['gold'])
 def shackles_stock(run,cards):
  # Legendary Shackles (2026-11-16 balance picks): only Forbidden One pieces the card pool does not hold yet; with all five,
  # Exodia support cards (the Exodia shop category's other cards) instead.
  held={g.BY_ID[cid]['name'] for cid in run.get('pool',[]) if cid in g.BY_ID}
  missing=[g.BY_NAME[n] for n in sorted(archetype_relics.EXODIA-held)]
  return missing or [c for c in cards if shop_rewards.matches(c,'exodia') and c['name'] not in archetype_relics.EXODIA]
 def acquire_relic(run,key,rng=random):
  """Add a relic and run its on-acquire effects; returns any cards it grants."""
  if run.get('cards_only'):raise ValueError('Relics are disabled in this run.')
  import choice_relics
  _price_mod=lambda:max(0,1-amount(run,'discount')/100)*ar.price_mult(run)
  _pre_mod=_price_mod();obtained=[]
  run['artifacts'].append(key)
  if key=='bounty_list':ensure_bounty(run,rng,force=True)
  if key=='booster_shelf':ensure_shop_packs(run,rng)
  if key=='final_hour' and acts.allows(run,g.BY_NAME['Final Countdown']['id']):obtained.append(g.BY_NAME['Final Countdown']['id'])
  # Ninja Scroll, Destiny Hourglass, Guardian Arsenal and Scorpion Emblem bring 1 card of their pool (2026-11-16 balance picks).
  # Not for decks the player does not build from the card pool, or a randomized run's own cards.
  if key in archetype_relics.STARTER_CARD and not (copies_deck(run) or CHARACTERS[run['character']].get('engine_deck') or random_cards.has_pool(run)):
   cards=[c for c in g.CARDS if acts.allows(run,c['id']) and unlocks.card_allowed(c) and archetype_relics.matches(key,c)]
   if cards:obtained.append(rng.choices(cards,weights=[card_rarity.weight(c['id']) for c in cards],k=1)[0]['id'])
  if key=='stamp':run['stamped_singles']=0
  if key=='ankh' and ar.can_heal(run,between=True):run['lp']=run['lp']+2000
  if any(f['relic']=='grand_bazaar' for f in relic_fusions.fuse(run)):ensure_shop_packs(run,rng)
  # A new discount relic, or a fusion that changes the total discount, reprices the unsold stock.
  if _price_mod()!=_pre_mod:
   _new_mod=_price_mod();_old_mod=_pre_mod
   if _old_mod>0:
    for _it in run['shop']:
     if not _it.get('sold') and not _it.get('greed'):_it['price']=max(1,round(_it['price']*_new_mod/_old_mod))
  # Choice relics wait for the player's pick; Relic Picker and Card Picker are used up by it.
  if key in ar.CONSUMED_RELICS and key in run['artifacts']:run['artifacts'].remove(key)
  relic_fusions.greed_free_relic(run,rng)
  if key=='relic_picker':choice_relics.queue_relic_pick(run,rng)
  if key=='card_picker':run['card_picks']=run.get('card_picks',0)+1
  if key=='name_changer':run['name_change_picks']=run.get('name_change_picks',0)+1
  # A weighted relic that fused straight away has no face left to choose.
  if key in ('weighted_coins','weighted_dice') and key in run['artifacts']:choice_relics.queue_weight_pick(run,key)
  return obtained
 def buy(run,index,rng=random):
  cursed_relics.require_choice(run)
  if run['stage']!='shop':raise ValueError('Shop is closed.')
  item=run['shop'][index]
  if run.get('cards_only') and item['kind'] not in ('single','pack'):raise ValueError('Only singles and boosters can be bought in this run.')
  if run.get('challenge_level')==-1 and item['kind']=='artifact':raise ValueError('Relics are disabled at LVL -1.')
  if copies_deck(run) and item['kind']!='artifact':raise ValueError('Copycat borrows the opponent deck and can only buy relics.')
  if CHARACTERS[run['character']].get('engine_deck') and item['kind']!='artifact':raise ValueError('The Dueling Engine uses reward decks and can only buy relics.')
  import payment
  if item['sold']:raise ValueError('Item unavailable.')
  if ar.restock_locked(run,item):raise ValueError('Cursed Restock: you can only buy one item per reroll.')
  if not payment.can_pay(run,item['price']):payment.pay(run,item['price'],'this item')
  if item['kind']=='artifact' and item['id']=='golden_sleeve':
   from golden_cards import choices,pending
   available=set(run['pool'][i] for i in run.get('selected',[]))-set(choices(run))
   if len(available)<=pending(run):raise ValueError('Your current deck has no undesignated card for another Golden Card Sleeve.')
  obtained=[]
  if item['kind']=='single':
   if not unlocks.card_allowed(g.BY_ID[item['id']]):raise ValueError('This card is still locked. See Collection unlocks.')
   obtained=list(item.get('bundle') or [item['id']])
   if amount(run,'single_stamp'):
    run['stamped_singles']=run.get('stamped_singles',0)+1
    if run['stamped_singles']%max(1,amount(run,'single_stamp'))==0:obtained.append(rng.choice([c for c in g.CARDS if acts.allows(run,c['id']) and unlocks.card_allowed(c)])['id'])
  elif item['kind']=='pack':
   obtained=random_cards.open_pack(run,rng) if item['id']==random_cards.RANDOM_PACK else open_pack(item['id'],rng,run,personal=True)
   if item['id']!=random_cards.RANDOM_PACK:acts.register_pack(run,item['id'])
  elif item['kind']=='deck':
   obtained=item['cards'][:]
   if not obtained or any(cid not in g.BY_ID for cid in obtained):raise ValueError('This starter deck is invalid.')
  if item['kind']=='deck':
   _prof=storage.profile();_prof['decks_bought']=_prof.get('decks_bought',0)+1;storage.write(storage.ROOT/'profile.json',_prof)
  elif item['kind']=='artifact':obtained+=acquire_relic(run,item['id'],rng)
  if item['kind'] in ('single','pack') and amount(run,'purchase_clone'):
   obtained+= [cid for cid in obtained[:] if rng.random()<amount(run,'purchase_clone')/100]
  run['last_misprints']=[]
  if owns(run,'faulty_printer') and item['kind'] in ('single','pack'):
   _chance=amount(run,'faulty')/100;_faulty=run.setdefault('card_mods',{});_fresh=[]
   for _offset,_cid in enumerate(obtained):
    _c=g.BY_ID.get(_cid)
    if not _c or not _c['data']['type']&1:continue
    if rng.random()<_chance:
     _delta=[max(-(_c['atk'] or 0),rng.randint(-1000,1000)),max(-(_c['defense'] or 0),rng.randint(-1000,1000))]
     from feedback_update import RACE_VALUES, ATTRIBUTE_VALUES
     # Only Types that monsters in the card pool actually have (no Psychic, Wyrm, Cyberse...).
     _pool_types=sorted({RACE_VALUES[c['race']] for c in g.CARDS if c['data']['type']&1 and c['race'] in RACE_VALUES})
     _delta.extend([rng.choice(_pool_types),rng.choice(list(ATTRIBUTE_VALUES.values()))])
     _faulty[str(len(run['pool'])+_offset)]=_delta
     _race={v:k for k,v in RACE_VALUES.items()}.get(_delta[2],_c['race']);_attribute={v:k for k,v in ATTRIBUTE_VALUES.items()}.get(_delta[3],_c['attribute'])
     _fresh.append(dict(pool=len(run['pool'])+_offset,id=_cid,name=_c['name'],atk=_c['atk'] or 0,defense=_c['defense'] or 0,datk=_delta[0],ddef=_delta[1],race=_c['race'],new_race=_race,attribute=_c['attribute'],new_attribute=_attribute))
   run['last_misprints']=_fresh
  stats=run.setdefault('stats',{})
  if not payment.in_lp(run):stats['coins_spent']=stats.get('coins_spent',0)+item['price']
  if item['kind']=='pack':stats['packs_bought']=stats.get('packs_bought',0)+1
  if item['kind']=='single':run['singles_bought']=run.get('singles_bought',0)+1
  if item['kind']=='artifact':run['relics_bought']=run.get('relics_bought',0)+1
  if item['kind']=='pack':run['bought_pack_ids']=sorted(set(run.get('bought_pack_ids',[]))|{item['id']})
  if item['kind'] in ('single','pack','deck'):run['card_purchases']=run.get('card_purchases',0)+1
  run['pool']+=obtained;run['purchased']+=len(obtained);payment.pay(run,item['price'],'this item');item['sold']=True
  if ar.has(run,'cursed_cursed_restock') and not item.get('greed'):run['restock_bought']=True
  if item.get('greed'):run['greed_relic_taken']=ar.encounter_key(run)
  if item['kind']=='artifact' and item['id'] in (run.get('relic_locks') or []):
   run['relic_locks']=[key for key in run['relic_locks'] if key!=item['id']]
  if item['kind']=='pack' and (amount(run,'pack_refund') or ar.has(run,'cursed_cursed_refund')):
   refund=min(item['price']-1,amount(run,'pack_refund')+20*ar.copies(run,'cursed_cursed_refund'));run['gold']+=refund;stats=run.setdefault('stats',{});stats['coins_earned']=stats.get('coins_earned',0)+refund
  update_profile(run);save(run);return obtained
 def buy_many(run,indices,rng=random):
  indices=list(dict.fromkeys(int(i) for i in indices))
  if not indices:return []
  if any(i<0 or i>=len(run['shop']) for i in indices):raise ValueError('Unknown shop item.')
  items=[run['shop'][i] for i in indices]
  if run.get('cards_only') and any(x['kind'] not in ('single','pack') for x in items):raise ValueError('Only singles and boosters can be bought in this run.')
  import payment
  if not payment.can_pay(run,sum(x['price'] for x in items)):payment.pay(run,sum(x['price'] for x in items),'these items')
  if run['stage']!='shop' or any(x['sold'] for x in items):raise ValueError('Item unavailable.')
  if ar.has(run,'cursed_cursed_restock') and (sum(not x.get('greed') for x in items)>1 or any(ar.restock_locked(run,x) for x in items)):raise ValueError('Cursed Restock: you can only buy one item per reroll.')
  if copies_deck(run) and any(x['kind']!='artifact' for x in items):raise ValueError('Copycat can only buy relics.')
  if CHARACTERS[run['character']].get('engine_deck') and any(x['kind']!='artifact' for x in items):raise ValueError('The Dueling Engine can only buy relics.')
  if any(x['kind']=='single' and not unlocks.card_allowed(g.BY_ID[x['id']]) for x in items):raise ValueError('Card is locked.')
  _out=[];_all_mis=[]
  for i in indices:
   _cards=buy(run,i,rng);_all_mis+=run.get('last_misprints',[])
   item=run['shop'][i]
   receipt=acts.pack_receipt(run,item['id'],_cards,personal=True) if item['kind']=='pack' else dict(id=item['id'],cards=_cards)
   _out.append(dict(kind=item['kind'],**receipt))
  run['last_misprints']=_all_mis
  return _out
 for name in ['acquire_relic','load_run','save','open_pack','new_run','copy_deck','engine_deck','routes','prepare_duel','opponent_deck','rewards','finish_duel','restock','reroll_price','reroll_shop','lock_relic','sell_relic','buy','buy_many','unlock_text','unlock_rule','update_profile']:
  setattr(g,name,locals()[name])
 g.bounty_complete=bounty_complete
 g.ensure_bounty=ensure_bounty
 g.bounty_objectives=BOUNTY_OBJECTIVES
