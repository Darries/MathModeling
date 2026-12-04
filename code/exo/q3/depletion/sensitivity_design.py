"""OAT candidates inside the problem's stated battery and efficiency ranges."""
import copy,math

def variant(base,mass_kg=2.,efficiency=.60):
    if isinstance(mass_kg,bool) or not math.isfinite(mass_kg) or not 1<=mass_kg<=4:raise ValueError('Battery mass in problem range 1..4kg required')
    if isinstance(efficiency,bool) or not math.isfinite(efficiency) or not .55<=efficiency<=.70:raise ValueError('Efficiency in problem range .55.. .70 required')
    case=copy.deepcopy(base);d=case['config']['device'];old_mass=d['battery_mass_kg']
    # Baseline construction places the battery at the waist, not in the backpack.
    d['mass_distribution_kg']['waist']+=mass_kg-old_mass;d['battery_mass_kg']=mass_kg;d['electromechanical_efficiency']=efficiency
    case['config']['initial_battery_Wh']=180*mass_kg
    assert math.isclose(sum(d['mass_distribution_kg'].values()),d['body_mass_kg']+mass_kg,abs_tol=1e-10)
    case['baseline_case_id']=base['case_id'];case['case_id']=f"{base['case_id']}-B{mass_kg:g}-eta{efficiency:g}"
    case['sensitivity_group']='battery_mass' if efficiency==.60 and mass_kg!=2 else ('efficiency' if mass_kg==2 and efficiency!=.60 else 'baseline')
    return case

def build_cases(design):
    bases=[c for c in design['cases'] if c['terrain'] in ('T0','T1','T4') and c['initial_fatigue']==.2 and c['capacity_scale']==1]
    assert len(bases)==6
    params=[(1,.60),(2,.60),(3,.60),(4,.60),(2,.55),(2,.70)]
    return [variant(base,m,e) for base in bases for m,e in params]
