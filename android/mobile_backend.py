"""Thin mobile transport over the shared campaign rules."""
import json, random, re
import campaign as g, content, storage, achievement_model, passives, random_cards
import campaign_acts as acts

run=None
tag_session=None

def partial(result=None, persist=False, **patch):
 return json.dumps(dict(partial=True,persist=persist,result=result,**patch),ensure_ascii=False)

def state():
 storage.registered_cards()
 storage.register_collection(run)
 cards=storage.registered_cards();history=storage.run_history();slots=storage.run_slots();slot=storage.active_slot();profile=storage.profile()
 # Sleeves whose rule the profile already meets (e.g. "win with N duelists" from wins before sleeves existed, or wins
 # merged from a linked device) are granted on load, not only when a run ends (user report, 2026-11-12).
 import sleeve_progress
 if sleeve_progress.evaluate(profile):storage.write(storage.ROOT/'profile.json',profile)
 # randomCards changes when the run's randomized cards do; the client then asks for them ('random-cards').
 return dict(registeredCards=cards,history=history,run=run,slots=slots,activeSlot=slot,profile=profile,settings=storage.settings(),achievements=achievement_model.entries(profile),randomCards=random_cards.client_key(run),actPinOptions=acts.pin_options(run) if run else [])

def restartable(r):
 """A run can be restarted with R until its first duel ends: first loop, no duel won or lost yet."""
 return bool(r) and not r.get('loop') and r.get('act',1)==1 and int(r.get('round',0))==0 and r.get('stage') not in ('gameover','complete') and not r.get('secret_challenge') and r.get('history_mode')!='tag'

def dispatch(raw):
 global run,tag_session
 req=json.loads(raw);action=req['action'];value=req.get('value');result=None
 if action in ('relic-pick','relic-pick-reroll','card-pick','name-change','weight-pick'):
  if run and run.get('cards_only'):raise ValueError('Relics are disabled in this run.')
  import choice_relics
  {'relic-pick':lambda:choice_relics.choose_relic(run,str(value)),'relic-pick-reroll':lambda:choice_relics.reroll_relic(run),
   'card-pick':lambda:choice_relics.pick_card(run,value),'name-change':lambda:choice_relics.change_name(run,value),
   'weight-pick':lambda:choice_relics.choose_weight(run,value)}[action]()
  g.save(run);return json.dumps(state(),ensure_ascii=False)
 if action=='draft-duel-setup':
  import draft_relics
  return partial(draft_relics.duel_setup(value))
 if action=='choose-monster-type':
  from feedback_update import choose_type
  choose_type(run,value);g.save(run);return json.dumps(state(),ensure_ascii=False)
 if action in ('card-sources','cpu-catalog'):
  import campaign_catalog
  return partial(campaign_catalog.card_sources(value) if action=='card-sources' else campaign_catalog.watch_catalog())
 if action=='free-packs-seen':
  if run:run['free_packs']=[];g.save(run)
  return json.dumps(state(),ensure_ascii=False)
 if action=='draft-random-cards':
  return partial(random_cards.draft_cards(value or {}))
 if action=='random-cards':
  random_cards.install(run)
  return partial(dict(key=random_cards.client_key(run),cards=random_cards.client_cards() if run and run.get('random_cards') else []))
 if action=='pack-inspect':
  from pack_odds import inspect_pack
  pid=value['id'] if isinstance(value,dict) else value
  view,personal=None,False
  if isinstance(value,dict):
   if type(value.get('starter')) is int:view,personal={'act':1,'character':value['starter']},True
   elif value.get('campaign'):view,personal=run,bool(value.get('personal'))
  if view and (pending:=view.get('act_transition')):
   offer=acts.offer_id(pid) if acts.consolidates(view) else pid
   if offer in pending['choices'] or offer in pending['carryable']:
    view,personal=dict(view,act=pending['incoming']),False
  return json.dumps(dict(result=inspect_pack(pid,storage.profile(),view,personal=personal)),ensure_ascii=False)
 if action.startswith('device-sync-'):
  import progress_sync
  result=progress_sync.dispatch(action[12:],value)
  return json.dumps(dict(**state(),result=result,persist=action!='device-sync-read'),ensure_ascii=False)
 if action.startswith('collector-'):
  import collector
  result=collector.dispatch(action[10:],value)
  if action=='collector-import' and run and int(run.get('_save_slot',storage.active_slot()))==int(value['source']):run=None
  return json.dumps(dict(**state(),result=result),ensure_ascii=False)
 if action=='reward-progress':
  from duel_rewards import progress
  return json.dumps({'result':progress(value['run'],value['events'],g.BY_ID,value.get('victory',False))})
 if action.startswith('tag-'):
  from tag_campaign import TagCampaign
  def checkpoint():
   storage.write(storage.ROOT/'tag-host.json',tag_session.checkpoint())
  if action=='tag-auto-preview':
   from copy import deepcopy
   preview=deepcopy(value);g.auto_deck(preview);result=preview['selected']
  elif action=='tag-profile':storage.write(storage.ROOT/'profile.json',value)
  elif action=='tag-create':
   tag_session=TagCampaign(value['characters'],value['profiles'],value.get('level',0),lobby=value.get('lobby',False),variants=value.get('variants',(0,0)));tag_session.room_code=value['code'];checkpoint();result=tag_session.view(0)
  elif action=='tag-restore':
   data=storage.read(storage.ROOT/'tag-host.json')
   code=value['code'] if isinstance(value,dict) else value
   if not data or data.get('room_code')!=code:
    if not (isinstance(value,dict) and value.get('optional')):raise ValueError('This host has no saved run for that room.')
   else:
    tag_session=TagCampaign.restore(data);result=tag_session.view(0)
  elif tag_session is None:raise ValueError('No tag run is active.')
  elif action=='tag-command':result=tag_session.command(value['seat'],value['request']);checkpoint()
  elif action=='tag-view':result=tag_session.view(int(value))
  elif action=='tag-receipt':result=tag_session.receipt(value['seat'],value['id'])
  elif action=='tag-pause':tag_session.paused=bool(value);checkpoint()
  elif action=='tag-journal':
   tag_session.journal(value)
   if value.get('checkpoint',True):checkpoint()
   return partial(persist=value.get('checkpoint',True))
  elif action=='tag-admin':result=tag_session.admin(value);checkpoint()
  elif action=='tag-journal-trim':tag_session.trim_journal(value['count']);checkpoint()
  elif action=='tag-finish':tag_session.finish(value['winner'],value['lp'],value['events'],value.get('reason',0));checkpoint()
  else:raise ValueError('Unknown tag operation.')
 elif action=='import-profile':result=storage.merge_desktop_profile(value,[g.unlock_rule(i)[0] for i in content.PLAYABLE_IDS[2:]])
 elif action=='unlock-cpu-viewer':
  profile=storage.profile();profile['cpu_viewer_unlocked']=True;storage.write(storage.ROOT/'profile.json',profile)
 elif action=='remember-level':
  import challenge_levels
  character=int(value['character']);profile=storage.profile()
  if character not in content.PLAYABLE_IDS or character not in profile['unlocked']:raise ValueError('Choose an unlocked character.')
  level=challenge_levels.validate(character,value['level'])
  profile.setdefault('character_last_levels',{})[str(character)]=level
  storage.write(storage.ROOT/'profile.json',profile)
 elif action=='init':
  import collector
  collector.load();run=g.load_run()
 elif action=='select-slot':
  slot=int(value);candidate=g.load_run(slot)
  if not candidate:raise ValueError('This slot has no valid saved run.')
  storage.select_slot(slot);run=candidate
 elif action=='new':
  value=value if isinstance(value,dict) else {'character':int(value)}
  slot=int(value.get('slot',storage.active_slot()));storage.run_path(slot)
  if storage.read(storage.run_path(slot)) and not value.get('replace'):raise ValueError('Confirm before replacing this saved run.')
  candidate=g.new_run(int(value['character']),level=int(value.get('level',0)),variant=int(value.get('variant',0)),
                      act_campaign=True,cards_only=value.get('cards_only') is True);candidate['_save_slot']=slot
  # The character's saved card marks (Character settings) start every new run.
  if storage.saved_marks(candidate['character']):candidate['card_marks']=storage.saved_marks(candidate['character'])
  g.save(candidate);storage.record_run_start(candidate);storage.select_slot(slot);run=candidate
  profile=storage.profile();profile.setdefault('character_last_levels',{})[str(candidate['character'])]=candidate.get('challenge_level',0);storage.write(storage.ROOT/'profile.json',profile)
 elif action=='restart-run':
  # Hidden PC restart (user, 2026-11-15: hold R for 3 seconds): same duelist, variant and level in the same slot,
  # only until the first duel of the run has ended.
  if not restartable(run):raise ValueError('The run can only be restarted before the end of its first duel.')
  slot=storage.active_slot()
  cards_only=value if isinstance(value,bool) else run.get('cards_only',False)
  candidate=g.new_run(int(run['character']),level=int(run.get('challenge_level',0)),variant=int(run.get('variant',0)),
                      act_campaign=acts.active(run),cards_only=cards_only);candidate['_save_slot']=slot
  # The character's saved card marks (Character settings) start every new run.
  if storage.saved_marks(candidate['character']):candidate['card_marks']=storage.saved_marks(candidate['character'])
  g.save(candidate);storage.record_run_start(candidate);storage.select_slot(slot);run=candidate
 elif action=='secret-champion':
  import secret_challenge
  run=secret_challenge.create(g)
 elif action=='secret-relicless':
  import secret_challenge
  run=secret_challenge.relicless(g,run)
 elif action=='champion':
  import endless
  endless.challenge(g,run)
 elif action=='next-loop':
  import endless
  endless.next_loop(g,run)
 elif action=='auto':g.auto_deck(run)
 elif action=='deselect-all':
  if content.fixed_deck(run):raise ValueError('This character uses a fixed deck.')
  run['selected']=[]
 elif action=='mark':
  # Card marks for this run (minotalen thread, 2026-11-16): Yes 1, No -1, Maybe removes it. relic_affinity.deck_cards
  # weighs a Yes as 2 more copies in the Deck and a No as none.
  cid,mark=int(value[0]),int(value[1])
  if cid not in g.BY_ID or mark not in (-1,0,1):raise ValueError('Unknown card')
  marks=dict(run.get('card_marks') or {});key=str(cid)
  if mark:marks[key]=mark
  else:marks.pop(key,None)
  run['card_marks']=marks
 elif action=='toggle':
  if content.copies_deck(run):raise ValueError('Copycat’s borrowed deck is read-only.')
  if content.fixed_deck(run):raise ValueError('The Dueling Engine uses a fixed deck chosen after victories.')
  # One index, or a list in order: quick deck-editor taps made while one was saving (mobile.js runDeckTaps, 2026-11-20).
  # A list is applied to a copy, so a refused add leaves the deck as it was.
  from approved_relics import copy_limit
  limit=copy_limit(run);selected=list(run['selected'])
  for index in (value if isinstance(value,list) else [value]):
   index=int(index)
   if index<0 or index>=len(run['pool']):raise ValueError('Unknown card')
   if index in selected:selected.remove(index);continue
   cid=run['pool'][index]
   if limit is not None and sum(g.limit_identity(run['pool'][i])==g.limit_identity(cid) for i in selected)>=limit:raise ValueError('Maximum three copies of a card.' if limit==3 else 'Singleton Pact allows only 1 copy of each card.')
   selected.append(index)
  run['selected']=selected
 elif action=='act-starter':acts.choose_starter(run,value)
 elif action=='act-transition':acts.transition(g,run,value,random)
 elif action=='pin-booster':acts.pin(run,value)
 elif action=='reward-target':
  opponent=str(int(value['opponent']));cid=int(value['card'])
  if int(opponent) not in run['routes'] or cid not in run.get('route_examples',{}).get(opponent,[]) or content.fixed_deck(run) or content.CHARACTERS[run['character']].get('engine_deck'):raise ValueError('Choose an available victory card.')
  run.setdefault('reward_targets',{})[opponent]=cid
 elif action=='choose':
  if int(value) not in run['routes'] or run.get('stage') in ('starter','act_transition'):raise ValueError('Unavailable opponent')
  run['opponent']=int(value)
  if acts.active(run):run['reward_target']=run.get('reward_targets',{}).get(str(value))
  if content.copies_deck(run):g.copy_deck(run)
  if content.CHARACTERS[run['character']].get('engine_deck'):g.engine_deck(run)
 elif action=='begin':
  g.prepare_duel(run)
  lua=(g.RUNTIME/'puzzles/shadow-run.lua').read_text(encoding='utf8')
  groups={}
  for cid,player,location in re.findall(r'Debug.AddCard\((\d+),(\d),\d,(LOCATION_\w+),',lua):groups.setdefault((int(player),location),[]).append(int(cid))
  info=re.findall(r'Debug.SetPlayerInfo\((\d),(\d+),(\d+),1\)',lua)
  run['mobile_duel']=dict(deck=groups.get((0,'LOCATION_DECK'),[]),enemy=groups.get((1,'LOCATION_DECK'),[]),extra=groups.get((0,'LOCATION_EXTRA'),[]),enemyExtra=groups.get((1,'LOCATION_EXTRA'),[]),lp=int(info[0][1]),enemyLP=int(info[1][1]),draw=int(info[0][2]),enemyDraw=int(info[1][2]),seed=random.randrange(1,2**31),responses=[],passives=passives.script(run))
 elif action=='response':
  wrapped=isinstance(value,dict) and 'response' in value
  response=value['response'] if wrapped else value
  run['mobile_duel']['responses'].append(response)
  save=bool(value.get('checkpoint',False)) if wrapped else True
  if save:g.save(run)
  return partial(persist=save,duelResponse=response)
 elif action=='duel-checkpoint':
  if run and run.get('mobile_duel'):g.save(run)
  return partial(persist=True)
 elif action=='finish':
  result=dict(protocol=1,id=run['duel']['id'],winner=value['winner'],lp=value['lp'],reason=value.get('reason',0),events=value.get('events',[]))
  g.finish_duel(run,result);run.pop('mobile_duel',None)
 elif action=='active-curses':
  import challenge_levels
  result=challenge_levels.active_modifiers(run or {})
 elif action=='peek-deck':
  if 'deck_spyglass' not in run['artifacts'] and run.get('mirror_copy')!='deck_spyglass':raise ValueError('Deck Spyglass is required.')
  opponent=int(value)
  if opponent not in run['routes']:raise ValueError('Unavailable opponent')
  import fallen_collectors
  fallen=fallen_collectors.opponent(run,opponent)
  if fallen:result=fallen['deck']['main']+fallen['deck']['extra']
  else:
   record=g.run_opponent_record(run,opponent)
   main,extra=record['main'],record['extra']
   result=main+extra
 elif action=='cursed-choose':
  import cursed_relics
  cursed_relics.choose(run,str(value))
 elif action=='cursed-reroll':
  import cursed_relics
  cursed_relics.reroll(run)
 elif action=='cursed-skip':
  import cursed_relics
  cursed_relics.skip(run)
 elif action=='reveal-opponent':
  import boss_selection
  result=boss_selection.reveal(run,value)
 elif action=='boss-reroll':
  import boss_selection
  result=boss_selection.reroll(g,run)
 elif action=='reward-reroll':
  import reward_slots
  result=reward_slots.reroll(run,value)
  g.update_profile(run)
 elif action=='reward-accept':
  import reward_slots
  reward_slots.accept(run,value)
  g.update_profile(run)
 elif action=='shop-reroll':result=g.reroll_shop(run)
 elif action=='relic-lock':result=g.lock_relic(run,int(value))
 elif action=='sell-relic':result=g.sell_relic(run,str(value))
 elif action=='buy-many':result=g.buy_many(run,value)
 elif action=='buy':result=g.buy(run,int(value))
 elif action=='reset-progress':storage.reset_progress();run=None
 elif action=='golden-card':
  from golden_cards import choose
  choose(run,value)
 elif action=='settings':storage.write(storage.ROOT/'settings.json',value)
 elif action=='notices':
  p=storage.profile();result=p.pop('achievement_notices',[]);storage.write(storage.ROOT/'profile.json',p)
 elif action=='sleeve-mark':
  import sleeve_progress
  p=storage.profile();result=sleeve_progress.mark(p,str(value));storage.write(storage.ROOT/'profile.json',p)
 elif action=='cheat':
  if value=='heartofthecards':
   p=storage.profile();p['unlock_all']=True;p['unlocked']=content.PLAYABLE_IDS;storage.write(storage.ROOT/'profile.json',p)
  elif value=='reliclessforall':
   p=storage.profile();p['relicless_unlocked']=True;storage.write(storage.ROOT/'profile.json',p)
  elif value=='alteregos':
   p=storage.profile();p['variants_unlocked']=True;storage.write(storage.ROOT/'profile.json',p)
  elif value=='polymerization':
   # Debug: show every fused relic in Collection, with its Fusion Material (normally revealed once fused in a run).
   import relic_fusions
   p=storage.profile();p['fused_relics']=sorted(set(p.get('fused_relics',[]))|relic_fusions.KEYS);storage.write(storage.ROOT/'profile.json',p)
  elif value=='sleevesforall':
   # Testing: every card sleeve can be chosen; sleeves_earned and the achievements stay as they are (sleeves.js).
   p=storage.profile();p['sleeves_all']=True;storage.write(storage.ROOT/'profile.json',p)
  elif value=='touchgrass':
   p=storage.profile();p.update(unlock_all=True,unlocked=content.PLAYABLE_IDS,relicless_unlocked=True,testing_all_clears=True,character_levels={str(i):6 for i in content.PLAYABLE_IDS});storage.write(storage.ROOT/'profile.json',p)
  elif str(value).strip().lower().startswith('relic:'):
   # relic:<key or name> gives the current solo run that relic (debug_codes.give_relic, user 2026-11-19).
   import debug_codes
   result=debug_codes.give_relic(run,str(value).strip()[len(debug_codes.RELIC_PREFIX):]);g.save(run)
  else:
   # <3 digits><duelist>lvl<level>: that duelist has beaten that Challenge Level (debug_codes.py).
   import debug_codes
   cleared=debug_codes.parse(value)
   if not cleared:raise ValueError('Unknown code')
   p=storage.profile();debug_codes.apply(p,*cleared);storage.write(storage.ROOT/'profile.json',p)
   result=dict(cleared=content.CHARACTERS[cleared[0]]['name'],level=cleared[1])
 else:raise ValueError('Unknown mobile action')
 if action in {'active-curses','peek-deck','tag-view','tag-receipt','tag-auto-preview'}:return partial(result)
 if run and action not in {'import-profile','init','select-slot','new','settings','notices','remember-level','unlock-cpu-viewer','cheat'} and not action.startswith('tag-'):g.save(run)
 if action=='mark':return partial(persist=True,runPatch={'card_marks':run['card_marks']})
 if action in {'toggle','auto','deselect-all'}:return partial(persist=True,runPatch={'selected':run['selected'],'last_played_at':run.get('last_played_at')})
 if action=='settings':return partial(persist=True,settings=storage.settings())
 return json.dumps(dict(**state(),result=result),ensure_ascii=False)
