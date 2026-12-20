"""Read-only, organizer-authenticated Bedrock briefing. No event-store access."""
import json
import boto3
from botocore.config import Config

MODEL = 'amazon.nova-lite-v1:0'
LANGUAGES = {'English':'plain English', 'Hindi':'Hindi in Devanagari script',
             'Hinglish':'conversational Hindi mixed with English, written in Roman letters'}
TASKS = {
 'team':'Brief the floor team before doors open. Give a practical next step based on the evidence.',
 'rehearse':'Propose a quick rehearsal for the supplied disruption category. Name the staff role to lead it and when to stop and ask the organizer.',
 'compare':'Explain the trade-off between the active plan and comfort-first to the organizer. Lower preference penalty is better. Compare coverage separately. Suggest what to check before choosing.'
}
KINDS = ['NONE','UNEXPECTED_FAMILY','ADDITIONAL_WHEELCHAIR','HEATER_FAILURE',
         'TABLE_UNAVAILABLE','FAMILY_CANCELLATION','NEW_SEPARATION','COMBINED']
NUMBERS = {'guests','reserve','moveLimit','verified','failed','unresolved','total'}
EXTRA = {'baselineVerified','baselineUnresolved','baselinePenalty','activePenalty'}
_client = None

def check(data):
    if not isinstance(data,dict) or set(data)!={'task','language','facts'}:
        raise ValueError()
    task,language,f = data['task'],data['language'],data['facts']
    if task not in TASKS or language not in LANGUAGES or not isinstance(f,dict):
        raise ValueError()
    numbers = NUMBERS | (EXTRA if task=='compare' else set())
    if set(f)!=numbers|{'failedCategory'} or f['failedCategory'] not in KINDS:
        raise ValueError()
    for k in numbers:
        if type(f[k]) is not int or not 0<=f[k]<=(100000000 if k.endswith('Penalty') else 100000):
            raise ValueError()
    if f['total']<1 or f['verified']+f['failed']+f['unresolved']!=f['total']:
        raise ValueError()
    if bool(f['failed']) != (f['failedCategory']!='NONE'):
        raise ValueError()
    if task=='compare' and f['baselineVerified']+f['baselineUnresolved']>f['total']:
        raise ValueError()
    return task,language,f

def request(task,language,f):
    prompt=TASKS[task]+' Write in '+LANGUAGES[language]+'. '
    prompt+=('Use two short sentences, under 65 words, plain text. The UI already shows the figures, so avoid digits, '
             'percentages and invented quantities. Use only the supplied facts. No names or table IDs. '
             'Do not describe proposed actions as completed. Never promise success, claim the plan is safe, '
             'or advise overriding accessibility needs or moving locked guests. A failed case differs from an unresolved test. '
             'failedCategory is one example of a failed test. If NONE, do not invent a failure. '
             'If asked for a rehearsal with no failure, suggest a hypothetical arrival drill. '
             'The counts describe a simulation only. The move limit applies to existing guests per disruption. ')
    return {'modelId':MODEL, 'messages':[{'role':'user','content':[{'text':prompt+json.dumps(f,sort_keys=True)}]}],
            'inferenceConfig':{'maxTokens':280,'temperature':0.2}}

def respond(status,body):
    return {'statusCode':status, 'headers':{'content-type':'application/json','cache-control':'no-store'},
            'body':json.dumps(body,ensure_ascii=False)}

def handler(event,context):
    global _client
    claims=event.get('requestContext',{}).get('authorizer',{}).get('jwt',{}).get('claims',{})
    if claims.get('token_use')!='access' or not claims.get('sub'):
        return respond(401,{'detail':'Organizer sign-in required.'})
    raw=event.get('body') or ''
    if not isinstance(raw,str) or len(raw)>1200 or event.get('isBase64Encoded'):
        return respond(400,{'detail':'Invalid briefing request.'})
    try:
        params=request(*check(json.loads(raw)))
    except (TypeError,ValueError,RecursionError):
        return respond(400,{'detail':'Check the saved certificate and comparison.'})
    try:
        if _client is None:
            _client=boto3.client('bedrock-runtime',config=Config(connect_timeout=2,read_timeout=12,
                                    retries={'total_max_attempts':1}))
        answer=_client.converse(**params)
        msg=' '.join(p.get('text','') for p in answer['output']['message']['content']).strip()
        if answer.get('stopReason')!='end_turn' or not 8<=len(msg)<=1000 or any(c.isdigit() for c in msg):
            return respond(502,{'detail':'The draft did not pass the output checks.'})
        print('Briefing completed',MODEL)
        return respond(200,{'provider':'Amazon Bedrock','model':MODEL,'text':msg})
    except Exception as exc:
        code=getattr(exc,'response',{}).get('Error',{}).get('Code',type(exc).__name__)
        print('Briefing failed',code)
        reason={'AccessDeniedException':'Model access denied. Check Bedrock permissions.',
                'ThrottlingException':'Bedrock is busy. Try again later.',
                'ValidationException':'Check model availability for this account.'}.get(code,'Bedrock is unavailable.')
        return respond(503,{'detail':reason})
