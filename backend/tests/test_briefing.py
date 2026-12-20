"""Offline checks for the read-only Bedrock integration."""
import json
import pytest
from botocore.session import Session
from botocore.validate import validate_parameters
from botocore.exceptions import ClientError
from unittest.mock import Mock
from infrastructure import briefing as b

FACTS=dict(guests=400,reserve=20,moveLimit=5,verified=9,failed=2,unresolved=0,total=11,failedCategory='TABLE_UNAVAILABLE')
def event(**kwargs):
    obj={'facts':FACTS,'task':'team','language':'Hinglish',**kwargs}
    return {'body':json.dumps(obj),'requestContext':{'authorizer':{'jwt':{'claims':{'token_use':'access','sub':'private-account'}}}}}
def result(text):
    return {'stopReason':'end_turn','output':{'message':{'content':[{'text':text}]}}}
@pytest.fixture
def model(monkeypatch):
    m=Mock()
    m.converse.return_value=result('Check accessible routes with the floor lead.')
    monkeypatch.setattr(b,'_client',m)
    return m

@pytest.mark.parametrize('language',['Hinglish','English','Hindi'])
def test_private_invoke(language,model):
    facts=dict(FACTS,activePenalty=7606,baselinePenalty=2972,baselineVerified=7,baselineUnresolved=0)
    resp=b.handler(event(task='compare',facts=facts,language=language),None)
    assert resp['statusCode']==200 and json.loads(resp['body'])['model']==b.MODEL
    params=model.converse.call_args.kwargs
    validate_parameters(params,Session().get_service_model('bedrock-runtime').operation_model('Converse').input_shape)
    assert 'private-account' not in str(params)
    assert b.LANGUAGES[language] in str(params)

@pytest.mark.parametrize('extra',[dict(instruction='private'),dict(facts=dict(FACTS,guestName='private')),
  dict(facts=dict(FACTS,verified=11)),dict(task='compare'),dict(language='arbitrary'),
  dict(facts=dict(FACTS,failedCategory='name')),dict(facts=dict(FACTS,reserve=False))])
def test_reject_unknown_fields(model,extra):
    assert b.handler(event(**extra),None)['statusCode']==400
    model.converse.assert_not_called()

def test_auth(model):
    assert b.handler({},None)['statusCode']==401
    ev=event()
    ev['requestContext']['authorizer']['jwt']['claims']['token_use']='id'
    assert b.handler(ev,None)['statusCode']==401
    model.converse.assert_not_called()

def test_refuse_untrusted_output(model):
    model.converse.return_value=result('It covers 100% of emergencies')
    assert b.handler(event(),None)['statusCode']==502
    model.converse.return_value=dict(result('Partial text'),stopReason='max_tokens')
    assert b.handler(event(),None)['statusCode']==502

def test_denied(model):
    model.converse.side_effect=ClientError({'Error':{'Code':'AccessDeniedException','Message':'private details'}},'Converse')
    resp=b.handler(event(task='rehearse'),None)
    assert resp['statusCode']==503 and 'private' not in resp['body']
    assert model.converse.call_count==1
