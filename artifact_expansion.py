"""Explicitly requested additions to the regular artifact pool."""
def install(artifact):
 from approved_relics import install as approved_install
 approved_install(artifact)
 for attr,name,art in [('LIGHT','Light Transplant','Luminous Spark'),('DARK','Dark Transplant','Mystic Plasma Zone'),('FIRE','Fire Transplant','Molten Destruction'),('WATER','Water Transplant','Umi'),('WIND','Wind Transplant','Rising Air Current'),('EARTH','Earth Transplant','Gaia Power')]:
  artifact('attribute_'+attr.lower(),name,90,f'Your monsters in your hand, Deck, GY and on the field become {attr}. With other Transplant relics, they have all of those Attributes.',art,'attribute',0,'offense',attr)
 artifact('arcane_resonance','Arcane Resonance',130,'Monsters you control gain 100 ATK for each face-up Spell/Trap on the field.','Mage Power','backrow_atk',100,'offense')
 artifact('waning_star','Waning Star',95,'Once per turn, at the start of your Standby Phase, reduce the Level of 1 random Level 2 or higher monster in your hand by 1 until the end of this turn.','Cost Down','hand_level',1,'draw')
 artifact('third_gate','The Third Gate',100,'Count non-Token cards from either player that would be sent to the GY. Banish every third card instead. The count resets at the start of each Duel.','Banisher of the Light','third_banish',3,'offense')
 artifact('exile_standard','Exile Standard',100,'Monsters you control gain 50 ATK for each face-up banished monster belonging to either player.','Soul Release','banished_atk',50,'offense')
 artifact('field_amplifier','Field Amplifier',120,'Double ATK/DEF increases applied by the effects of face-up Field Spells you control. ATK/DEF decreases are unchanged.','Terraforming','field_double',1,'offense')
 artifact('returning_tide','Returning Tide',300,'Once per turn, at the start of your Standby Phase, return 1 Spell/Trap on the field to the hand.','Giant Trunade','standby_bounce',1,'defense')
 artifact('final_hour','Final Hour',150,'When acquired, add 1 "Final Countdown" to your card pool. At the start of each Duel, add 1 "Final Countdown" to your hand.','Final Countdown','countdown',1,'draw')
 artifact('this_life_mine','This Life Is Mine',90,'The first time you pay LP to activate a card each Duel, recover the same amount.','Snatch Steal','this_life_mine',0,'healing')
 artifact('boss_monster','Boss Monster',100,"Once per Duel, negate the first opponent's effect that targets a Level 7 or higher monster you control.",'Tri-Horned Dragon','boss_monster',0,'defense')
 artifact('sword_and_shield','Sword and Shield',90,'Swap the original ATK and DEF of all monsters.','Shield & Sword','swap_base_ad',0,'offense')
 artifact('broken_limiter','Broken Limiter',110,'There is no three-copy limit for cards in your Deck.','Limiter Removal','broken_limiter',0,'other')
 artifact('lets_go_gambling',"Let's Go Gambling",85,'Once per turn, retry a coin toss or dice roll.','Roulette Barrel','retry_toss',0,'other')
 artifact('weighted_coins','Weighted Coins',100,'When acquired, choose heads or tails. Your coins are twice as likely to land on the chosen face.','Second Coin Toss','weighted_coins',0,'other')
 artifact('weighted_dice','Weighted Dice',100,'When acquired, choose a number from 1 to 6. Your dice are three times as likely to land on the chosen number.','Dice Re-Roll','weighted_dice',0,'other')
 artifact('terraforming_relic','Terraforming',90,'Add a random Field Spell from your Deck to your starting hand.','Terraforming','starting_field_spell',0,'draw')
 artifact('restless_stone','Restless Stone',120,'Once per turn, a Rock monster you control can change its battle position the turn it was Summoned or Set.','Stone Statue of the Aztecs','rock_reposition',0,'other')
 artifact('token_regiment','Token Regiment',90,'Tokens you control gain 750 ATK.',73915052,'token_atk',750,'offense')
 artifact('token_resonance','Token Resonance',100,'Tokens you control gain double the ATK and DEF from any card or relic.',73915053,'token_double',0,'offense')
 artifact('token_martyrs','Token Martyrs',90,'Each time a Token you control is destroyed, inflict 500 damage to your opponent.',60764582,'token_burn',500,'offense')
 artifact('protection_charm','Protection Charm',120,'If curses are active, 1 random curse is disabled until the end of the Duel. Relic Seal stops this.','Hallowed Life Barrier','protection_charm',0,'defense')
 artifact('fire_extinguisher','Fire Extinguisher',110,'Once per turn, negate the first effect damage you would take from a card. LP costs and relics are not affected.','Damage Condenser','first_effect_damage',0,'defense')
 artifact('hot_deck','Hot Deck',100,'Each time your opponent draws 1 or more cards, they also send that many cards from the top of their Deck to the GY.','Needle Worm','hot_deck',0,'offense')
 artifact('no_pain_no_gain','No Pain No Gain',70,'Earn 5 coins every time you lose LP, paid after each victory.','Attack and Receive','lp_loss_coins',5,'other')
 artifact('token_defender','Token Defender',90,'During your End Phase, if you control no monsters, Special Summon a Lamb Token (Beast/EARTH/Level 1/ATK 0/DEF 0) in Defense Position.','Stray Lambs','token_defender',0,'defense')
 artifact('the_creator','The Creator',300,'Once per turn, during your Standby Phase, Special Summon 1 monster from your GY. This relic appears less often than other relics.','The Creator','standby_revive',0,'other')
 artifact('normal_barrier','Normal Barrier',150,"Normal Monsters you control are unaffected by your opponent's Spell Cards.",'Spell Shield Type-8','normal_spell_immune',0,'defense')
 artifact('stand_tall','Stand Tall',90,'Stat reductions on monsters you control are halved.','Ceasefire','halve_debuffs',0,'defense')
 artifact('protect_the_weak','Protect the Weak',100,'While you control 2 or more monsters, your face-up monster with the lowest ATK cannot be attacked.','Guardian Angel Joan','guard_weakest',0,'defense')
 artifact('sacrifice_the_weak','Sacrifice the Weak',100,'While you control 2 or more monsters, your face-up monster with the highest ATK cannot be attacked.','Mirror Wall','guard_strongest',0,'defense')
 artifact('tenacity_of_the_weak','Tenacity of the Weak',100,'Your Level 3 or lower Normal Monsters cannot be destroyed by card effects.','Mokey Mokey','weak_normals_stand',0,'defense')
 # TRUANT's rework (Discord, 2026-11-13): each Spirit may return or stay, since Otohime and Tsukuyomi want to go back.
 artifact('good_spirits','Good Spirits',80,'Spirit monsters you control do not have to return to the hand during the End Phase. You choose for each one.','Spiritual Energy Settle Machine','spirit_may_return',0,'defense')
 for key,name,art,series,series_name in [
  ('dark_scorpion_squad','Dark Scorpion Squad','Mustering of the Dark Scorpions','0x1a','Dark Scorpion'),
  ('gravekeepers_union',"Gravekeeper's Union","Gravekeeper's Spy",'0x2e',"Gravekeeper's"),
  ('amazoness_hunters','Amazoness Hunters','Amazoness Archers','0x4','Amazoness'),
  ('harpies_of_a_feather','Harpies of a Feather','Harpie Lady Sisters','0x64','Harpie')]:
  # Dark Scorpion Squad also counts your GY (2026-11-16 balance picks; artifact_effects.py).
  artifact(key,name,90,f'Your {series_name} monsters{" and Don Zaloog" if series=="0x1a" else ""} gain 200 ATK for each face-up matching monster on the field{" and each matching monster in your GY" if series=="0x1a" else ""}.',art,'archetype_atk',200,'offense',series)
 artifact('demonic_pact','Demonic Pact',90,"Recover half the LP cost whenever you pay it for an Archfiend card. If Pandemonium prevents an Archfiend monster’s Standby Phase cost, recover half of the prevented amount.","Archfiend's Oath",'archfiend_cost',0,'healing')
 artifact('all_for_one_terrorking','All for One Terrorking',100,'Terrorking Archfiend gains 500 ATK for each other Archfiend on the field.','Checkmate','terrorking_atk',500,'offense','35975813')
 artifact('ojama_gang','Ojama Gang',60,'Ojama monsters gain 1,000 ATK for each face-up Ojama on the field.','Ojama Delta Hurricane!!','archetype_atk',1000,'offense','0xf')
 artifact('tribute_free','Tribute Free',110,'Level 7 or higher monsters you Tribute Summon require only 1 Tribute.','Ante','tribute_free',0,'other')
 artifact('fusion_time','Fusion Time',120,'Fusion Summon Fusion Monsters from your Extra Deck using materials from your field, without Polymerization.','Metamorphosis','fusion_time',0,'summoning')
 artifact('level_one','Level One',90,'Add a random Level 1–4 LV monster from your Deck to your starting hand.','Ultimate Insect LV1','starting_low_level',0,'draw')
 artifact('level_up_relic','LEVEL UP',90,'Add 1 "Level Up!" to your starting hand.','Level Up!','starting_level_up',0,'draw')
 artifact('overcharge','Overcharge',95,'Thunder monsters you control gain 200 ATK for each other face-up Thunder monster you control.','Battery Charger','overcharge',200,'offense')
 artifact('kindred_bond','Kindred Bond',95,'Monsters you control gain 100 ATK/DEF for each other face-up monster you control with the same Type.','Mystical Shine Ball','kindred_bond',100,'offense')
 artifact('restless_dead','Restless Dead',100,'Once per turn, at the start of your Standby Phase, if you control no monsters, Special Summon 1 random Zombie monster from your GY in Defense Position.','Call of the Mummy','standby_zombie_revive',0,'summoning')
 artifact('union_hangar','Union Hangar',90,'Add a random Union monster from your Deck to your starting hand.','Formation Union','starting_union',0,'draw')
 # User request 2026-11-09; with Union Dock and Union Hangar it fuses into Union Buster (relic_fusions.py).
 artifact('unionize','Unionize',80,'Monsters you control gain 300 ATK for each Union monster equipped to them.','Union Attack','union_equip_atk',300,'offense')
 artifact('ten_thousand_hands','Ten-thousand Hands',90,'Add a random Ritual Monster or Ritual Spell from your Deck to your starting hand.','Manju of the Ten Thousand Hands','starting_ritual',0,'draw')
 artifact('bounty_list','Bounty List',100,'Each Duel, receive a random bounty objective in the deck editor. Complete it to earn a random 50–120 coins.','WANTED: Seeker of Sinful Spoils','bounty_list',0,'economy')
 artifact('loyalty','Loyalty',100,'Your opponent cannot take control of monsters you control.','Blindly Loyal Goblin','loyalty',0,'defense')
