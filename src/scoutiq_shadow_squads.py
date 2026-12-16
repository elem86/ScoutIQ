"""Local squad planning. No analytical model or source-data writes."""
import copy
import csv
import io
import math
from numbers import Integral

# Stable slot IDs describe tactical slots, not inferred player positions.
ROLE = {
    'GK':'Goalkeeper','CB':'Centre-back','LB':'Full-back','RB':'Full-back',
    'LWB':'Wide defensive role','RWB':'Wide defensive role','DM':'Defensive midfielder',
    'CM':'Central midfielder','AM':'Attacking midfielder','LW':'Winger','RW':'Winger','ST':'Striker',
}

def line(y, *items):
    return [(slot, label, x, y) for slot, label, x in items]

BACK4 = line(23, ('LB','LB',14),('LCB','CB',38),('RCB','CB',62),('RB','RB',86))
BACK3 = line(23, ('LCB','CB',24),('CB','CB',50),('RCB','CB',76))
GK = line(8, ('GK','GK',50))
FORMATIONS = {
    '4-3-3': GK+BACK4+line(41,('DM','DM',50))+line(57,('LCM','CM',30),('RCM','CM',70))+line(80,('LW','LW',15),('ST','ST',50),('RW','RW',85)),
    '4-2-3-1': GK+BACK4+line(43,('LDM','DM',34),('RDM','DM',66))+line(66,('LW','LW',15),('AM','AM',50),('RW','RW',85))+line(86,('ST','ST',50)),
    '3-5-2': GK+BACK3+line(45,('LWB','LWB',10),('DM','DM',50),('RWB','RWB',90))+line(63,('LCM','CM',34),('RCM','CM',66))+line(84,('LST','ST',32),('RST','ST',68)),
    '4-4-2': GK+BACK4+line(58,('LW','LW',12),('LCM','CM',38),('RCM','CM',62),('RW','RW',88))+line(83,('LST','ST',32),('RST','ST',68)),
    '3-4-3': GK+BACK3+line(52,('LWB','LWB',10),('LCM','CM',38),('RCM','CM',62),('RWB','RWB',90))+line(82,('LW','LW',15),('ST','ST',50),('RW','RW',85)),
    '4-1-4-1': GK+BACK4+line(41,('DM','DM',50))+line(62,('LW','LW',12),('LCM','CM',38),('RCM','CM',62),('RW','RW',88))+line(86,('ST','ST',50)),
}
TIERS=('First choice','Backup','Target 1','Target 2','Target 3')
PRIORITIES=('Low','Normal','High')

def slots(formation):
    if formation not in FORMATIONS: raise ValueError('Unknown formation')
    return {s: {'label':label,'role':ROLE[label],'x':x,'y':y} for s,label,x,y in FORMATIONS[formation]}

def clean_text(value, limit, *, required=False):
    if not isinstance(value,str) or '\x00' in value or len(value)>limit or (required and not value.strip()):
        raise ValueError('Invalid or too long text field')
    return value.strip()

def exact_key(key):
    if not isinstance(key,(list,tuple)) or len(key)!=4: raise ValueError('Expected exact four-part player profile')
    c,s,p,r=key
    if not isinstance(p,Integral) or isinstance(p,bool) or p<=0 or r not in ROLE.values(): raise ValueError('Invalid player identity or role')
    return (clean_text(c,100,required=True),clean_text(s,100,required=True),int(p),r)

def blank_slot():
    return {'priority':'Normal','requirements':'','assignments':{}}

def new_plan(formation='4-3-3'):
    return {'version':1,'formation':formation,'notes':'','club_context':'','slots':{s:blank_slot() for s in slots(formation)}}

def validate_plan(plan):
    if not isinstance(plan,dict) or plan.get('version')!=1: raise ValueError('Unsupported plan format')
    layout=slots(plan.get('formation'))
    if not isinstance(plan.get('slots'),dict) or set(plan['slots'])!=set(layout): raise ValueError('Invalid formation slots')
    clean_text(plan.get('notes'),10000); clean_text(plan.get('club_context'),300)
    used=set()
    for s,v in plan['slots'].items():
        if not isinstance(v,dict) or v.get('priority') not in PRIORITIES or not isinstance(v.get('assignments'),dict): raise ValueError('Invalid slot')
        clean_text(v.get('requirements'),3000)
        for tier,p in v['assignments'].items():
            if tier not in TIERS or not isinstance(p,dict): raise ValueError('Invalid assignment')
            k=exact_key(p.get('key'))
            if k[3]!=layout[s]['role']: raise ValueError('Profile does not match the recorded role of this slot')
            if k[2] in used: raise ValueError('A player can only occupy one assignment in a scenario')
            used.add(k[2])
            clean_text(p.get('name'),300,required=True); clean_text(p.get('club'),300,required=True)
            m=p.get('minutes')
            if not isinstance(m,Integral) or isinstance(m,bool) or m<=0: raise ValueError('Invalid saved minutes')
    return plan

def assign(plan,slot,tier,key,name,club,minutes):
    p=copy.deepcopy(validate_plan(plan)); k=exact_key(key)
    if slot not in p['slots'] or tier not in TIERS: raise ValueError('Invalid slot or assignment tier')
    if not isinstance(minutes,Integral) or isinstance(minutes,bool) or minutes<=0: raise ValueError('Invalid saved minutes')
    p['slots'][slot]['assignments'][tier]={'key':list(k),'name':clean_text(name,300,required=True),'club':clean_text(club,300,required=True),'minutes':int(minutes)}
    return validate_plan(p)

def assignment_destinations(plan, source_slot, source_tier):
    """All other compatible locations, with their current occupant (or None)."""
    validate_plan(plan)
    layout=slots(plan['formation'])
    if source_slot not in layout or source_tier not in TIERS or source_tier not in plan['slots'][source_slot]['assignments']:
        raise ValueError('Choose an existing player assignment')
    role=layout[source_slot]['role']
    return {(s,t):copy.deepcopy(plan['slots'][s]['assignments'].get(t))
            for s,l in layout.items() if l['role']==role for t in TIERS
            if (s,t)!=(source_slot,source_tier)}


def reassign(plan, source_slot, source_tier, destination_slot, destination_tier, *, confirm_swap=False):
    """Move a saved snapshot to an empty assignment, or explicitly swap two.

    The operation preserves both snapshots, positional requirements and priorities.
    Never mutates the input plan; validate the complete result before one CAS save.
    """
    destinations=assignment_destinations(plan,source_slot,source_tier)
    destination=(destination_slot,destination_tier)
    if destination not in destinations:
        raise ValueError('Choose a different assignment in a compatible recorded role')
    if destinations[destination] is not None and confirm_swap is not True:
        raise ValueError('Confirm swapping the two assigned players')
    updated=copy.deepcopy(plan)
    source=updated['slots'][source_slot]['assignments']
    target=updated['slots'][destination_slot]['assignments']
    player=source.pop(source_tier)
    other=target.pop(destination_tier,None)
    target[destination_tier]=player
    if other is not None: source[source_tier]=other
    return validate_plan(updated)


def remove(plan,slot,tier):
    p=copy.deepcopy(validate_plan(plan)); p['slots'][slot]['assignments'].pop(tier,None); return validate_plan(p)

def slot_notes(plan,slot,priority,requirements):
    p=copy.deepcopy(validate_plan(plan)); p['slots'][slot]['priority']=priority; p['slots'][slot]['requirements']=clean_text(requirements,3000); return validate_plan(p)

def metadata(plan,notes,club_context):
    p=copy.deepcopy(validate_plan(plan)); p['notes']=clean_text(notes,10000); p['club_context']=clean_text(club_context,300); return validate_plan(p)

def formation_losses(plan,formation):
    validate_plan(plan); target=slots(formation); old=slots(plan['formation'])
    return [s for s,v in plan['slots'].items() if (s not in target or target[s]['role']!=old[s]['role']) and (v['assignments'] or v['requirements'] or v['priority']!='Normal')]

def change_formation(plan,formation,*,confirm_loss=False):
    if formation_losses(plan,formation) and not confirm_loss: raise ValueError('Confirm removal of incompatible assignments and requirements')
    p=copy.deepcopy(plan); old=slots(p['formation']); target=slots(formation)
    p['slots']={s:p['slots'][s] if s in old and old[s]['role']==v['role'] else blank_slot() for s,v in target.items()}; p['formation']=formation
    return validate_plan(p)

def coverage(plan,available=None):
    """Coverage is assigned depth, not quality or current contractual availability."""
    validate_plan(plan); result=[]
    for s,l in slots(plan['formation']).items():
        v=plan['slots'][s]; a=v['assignments']; usable=lambda t:t in a and (available is None or tuple(a[t]['key']) in available)
        result.append({'Slot':s,'Recorded role':l['role'],'Priority':v['priority'],'First choice':a.get(TIERS[0],{}).get('name','—'),'Backup':a.get(TIERS[1],{}).get('name','—'),'Targets':sum(t in a for t in TIERS[2:]),'First choice available':usable(TIERS[0]),'Backup available':usable(TIERS[1]),'Unavailable profiles':sum(available is not None and tuple(p['key']) not in available for p in a.values()),'Requirements':v['requirements']})
    return result

def slot_comparison(plan,slot,available):
    validate_plan(plan); a=plan['slots'][slot]['assignments']; return [tuple(a[t]['key']) for t in TIERS if t in a and tuple(a[t]['key']) in available]

def queue_recruitment(state,role):
    if role not in ROLE.values(): raise ValueError('Invalid recruitment role')
    from src.scoutiq_nine_role_navigation import REQUEST_KEY
    # Widget not instantiated on the shadow-squad page. Explicitly restore single-role mode.
    state['criteria_role']=role; state['recruitment_position_scope']='Single position'; state[REQUEST_KEY]='Recruitment search'

def safe_cell(v):
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')): return "'"+v
    return v

def export_csv(name,plan):
    validate_plan(plan); buf=io.StringIO(); w=csv.writer(buf)
    w.writerow(['Scenario','Formation','Club context','Scenario notes','Slot','Recorded role','Priority','Requirements','Assignment','Player','Profile club','Competition','Season','Player ID','Recorded minutes'])
    for s,l in slots(plan['formation']).items():
        v=plan['slots'][s]
        for t in TIERS:
            p=v['assignments'].get(t); k=p['key'] if p else ('','','','')
            w.writerow([safe_cell(x) for x in [name,plan['formation'],plan['club_context'],plan['notes'],s,l['role'],v['priority'],v['requirements'],t,p['name'] if p else '',p['club'] if p else '',*k[:3],p['minutes'] if p else '']])
    return buf.getvalue().encode('utf-8-sig')

from src.scoutiq_workspace import connect_workspace, initialize_workspace


class SquadStore:
    def __init__(self,connect=None):
        if connect is None:
            connect=connect_workspace
        self.connect=connect
    def _run(self,sql,params=(),fetch=None):
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql,params)
                if fetch=='all': return cur.fetchall()
                if fetch=='one': return cur.fetchone()
                return cur.rowcount
    def initialize(self):
        if self.connect is connect_workspace:
            return initialize_workspace()
        from pathlib import Path
        return self._run((Path(__file__).resolve().parents[1]/'sql'/'04_create_shadow_squads.sql').read_text(encoding='utf-8'))
    def lists(self):
        return self._run('SELECT id,name,updated_at,revision FROM scoutiq_recruitment.shadow_squads ORDER BY lower(name),id',fetch='all')
    def get(self,id):
        return self._run('SELECT * FROM scoutiq_recruitment.shadow_squads WHERE id=%s',(id,),fetch='one')
    def create(self,name,plan):
        import json
        validate_plan(plan)
        return self._run('INSERT INTO scoutiq_recruitment.shadow_squads(name,plan) VALUES (%s,%s::jsonb) RETURNING id',(clean_text(name,100,required=True),json.dumps(plan)),fetch='one')
    def save(self,id,revision,name,plan):
        import json
        validate_plan(plan)
        row=self._run('UPDATE scoutiq_recruitment.shadow_squads SET name=%s,plan=%s::jsonb,revision=revision+1,updated_at=now() WHERE id=%s AND revision=%s RETURNING revision',(clean_text(name,100,required=True),json.dumps(plan),id,revision),fetch='one')
        if not row: raise ValueError('Scenario was changed or removed elsewhere. Reload before saving.')
        return row
    def delete(self,id,revision):
        if self._run('DELETE FROM scoutiq_recruitment.shadow_squads WHERE id=%s AND revision=%s',(id,revision))!=1: raise ValueError('Scenario was changed or removed elsewhere. Reload before deleting.')

# scoutiq-standalone-sqlite-v1
