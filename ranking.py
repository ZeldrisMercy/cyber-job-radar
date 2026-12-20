"""Transparent bilingual triage. Return structured signals, never job descriptions."""
import html
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

CONFIG = json.loads(Path(__file__).with_name('ranking.json').read_text())
SKILLS = {name: re.compile(pattern) for name, pattern in CONFIG['skills'].items()}
BRAZIL = re.compile(r'\b(brasil|brazil|br|sao paulo|rio de janeiro|curitiba|florianopolis|porto alegre|recife|minas gerais|brasilia|salvador|fortaleza|campinas)\b')
METRO = re.compile(r'\b(belo horizonte|contagem|betim|nova lima|bh)\b')
REMOTE = re.compile(r'\b(remote|remot[oa]s?|home office|teletrabalho|work from home|anywhere|worldwide)\b')
SENIOR = re.compile(r'\b(senior|sr|snr|principal|staff|lead|head|manager|diretor|director|vp|gerente|coordenador|especialista|lider|chief|master|architect|arquiteto|arquiteta|specialist iii|distinguished|executive|ciso|iii|iv|(?:l|n|tier |level |nivel )[3-5])\b')
DEFENSE = re.compile(r'\b(soc|blue team|defensive security|security operations|incident response|resposta a incidentes|csirt|dfir|threat hunting|detection engineer|mdr|sirt|secops)\b')
SECURITY = re.compile(r'security|seguranca|cyber|ciber|\b(iam|grc|pam|siem|edr|infosec|firewall|devsecops)\b')
INFRA = re.compile(r'infra|network|redes|linux|sysadmin|systems? admin|cloud engineer|\b(sre|sysops|devops|n2|l2|tier 2)\b')
EXCLUDE = re.compile(r'\b(noc|network operations?|service desk|help ?desk|customer support|sales|account executive|recruiter|talent acquisition|customer success|security guard)\b|suporte (?:tecnico )?(?:n1|nivel 1)\b|\b(?:l1|tier 1) (?:it )?support\b')
FOREIGN = re.compile(r'\b(?:us|u\.s\.|usa|united states|uk|eu|emea|canada|europe|india|australia)[ -]only\b|must (?:reside|be (?:based|located)) in (?:the )?(?:united states|us\b|u\.s\.|uk\b|europe|canada|india)|(?:active|require[ds]?) (?:a )?(?:us |security |secret )clearance')
LOCAL = re.compile(r'(?:must (?:live|be (?:based|located)) in|residir em|residencia obrigatoria em|presencial em) (?:sao paulo|rio de janeiro|curitiba|brasilia|porto alegre)\b')


def normalize(value):
    text = unicodedata.normalize('NFKD', value.casefold())
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).split())


def classify(title, location='', description='', workplace='', weights=None):
    weights = CONFIG['weights'] if weights is None else weights
    title = normalize(title)
    geo = normalize(f"{title} {location or ''} {workplace or ''}")
    # Greenhouse returns escaped HTML whose own entities are escaped again.
    markup = re.sub(r'<[^>]{1,512}>', ' ', html.unescape((description or '')[:64000]))
    body = normalize(html.unescape(markup))
    signature = None
    if len(body) >= 500 and len(description or '') <= 64000 and len(set(body.split())) >= 60:
        signature = sha256(body.encode()).hexdigest()
    text = f'{title} {body}'
    skills = [name for name, pattern in SKILLS.items() if pattern.search(text)]
    defense = bool(DEFENSE.search(title))
    infra = bool(INFRA.search(title))
    security = bool(SECURITY.search(title))
    specialist = bool(set(skills) & {'Firewall', 'SIEM', 'EDR', 'Incident response', 'IAM'})
    if defense:
        track = 'defense'
    elif infra and (security or specialist):
        track = 'infra_security'
    elif security:
        track = 'security'
    elif infra:
        track = 'infra'
    else:
        track = 'support'

    metro = bool(METRO.search(geo))
    brazil = metro or bool(BRAZIL.search(geo))
    remote = bool(REMOTE.search(geo)) and not re.search(r'\b(no remote|not remote|nao remoto)\b', geo)
    if brazil and ' | ' in (location or ''):
        # A remote option attached to a different city is not a Brazil-wide offer.
        places = [normalize(x) for x in location.split(' | ')]
        remote = remote and (bool(REMOTE.search(normalize(f"{title} {workplace or ''}")))
                             or any(REMOTE.search(p) and (BRAZIL.search(p) or METRO.search(p))
                                    for p in places))
    region = 'brazil' if brazil else 'remote' if remote or re.search(r'latam|latin america|americas|global|south america', geo) else 'other'
    senior = bool(SENIOR.search(title))
    junior = bool(re.search(r'\b(junior|jr|entry[ -]level|trainee|nivel 1|tier 1|l1|n1|(?:analyst|technician|engineer|soc) i)\b', title))
    mid = bool(re.search(r'\b(pleno|mid|intermediate|ii)\b', title))
    blocked = (bool(EXCLUDE.search(title)) and not defense) or bool(
        re.search(r'\b(intune|m365|microsoft 365)\b', title) and not security and not specialist)
    governance = bool(re.search(r'\b(grc|compliance|conformidade)\b', title)) and not defense
    adjacent = bool(re.search(r'\bdevops\b', title)) and not (security or defense)
    rules = {
        'junior': junior and not senior and not mid, 'senior': senior, 'mid': mid and not senior,
        'security_plus': 'Security+' in skills, 'english': 'English' in skills,
        'systems': 'Networking' in skills or 'Linux' in skills,
        'support_path': bool(re.search(r'(?:experiencia|experience).{0,60}(?:suporte tecnico|technical support|it support)', body)),
        'brazil_remote': brazil and remote, 'metro': metro,
        'local_only': bool(LOCAL.search(text)) and not metro,
        'foreign_only': bool(FOREIGN.search(f'{geo} {body}')),
    }
    reasons = [track] + [name for name, hit in rules.items() if hit]
    score = sum(weights[k] for k in reasons)
    regional = bool(re.search(r'\b(latam|latin america|americas|worldwide|anywhere|south america)\b', geo))
    if blocked or rules['foreign_only'] or rules['local_only']:
        tier = 'hold'
    elif (governance or adjacent or (region == 'remote' and not remote)
          or senior or region == 'other' or (track == 'support' and not specialist)
          or (region == 'remote' and not regional)
          or (brazil and not metro and not remote)):
        tier = 'review'
    else:
        tier = 'priority' if score >= 40 else 'review'
    if governance or adjacent:
        reasons.append('verify_scope')
    if blocked:
        reasons.append('scope')
    if not (metro or (remote and (brazil or regional))):
        reasons.append('verify_location')
    return dict(copy_hash=signature, track=track, score=score, reasons=reasons, skills=skills, tier=tier,
                region=region, description_used=bool(body), remote_hint=remote)
