import pytest
from estudiante.memory import Memory
from estudiante.persistence.partial_recovery import recover_expertise


def test_partial_recovery_does_not_invent_neural_state_or_overwrite(tmp_path):
    record={'schema':'estudiante.brain.expertise.v1','episodes':[{'id':5,'task_id':'T12','ts':'2026-01-01','action':{'tool':'blender.cr7','op':'test','params':{},'context_tags':[]},'outcome':'partial','error_class':'','error_detail':'','cause_hypothesis':'propuesta','verified':False,'reward':-1,'master_tokens':0}], 'lessons':[{'id':7,'episode_ids':[5],'rule':'revisar','status':'hipotesis','created_at':'2026-01-01'}], 'contributions':[{'id':8,'episode_id':5,'agent':'test','model':'test','kind':'hypothesis','external_id':'abc','prompt':'','detail':'','evidence':{'proof':False},'created_at':'2026-01-01'}]}
    db=tmp_path/'backup.sqlite'; result=recover_expertise(record,db)
    assert result['neural_state']=='NOT_RESTORED'
    m=Memory(db)
    try:
        assert m.get_episode(5).cause_hypothesis=='propuesta'
        assert m.find_contribution('abc').evidence=={'proof':False}
        assert m.list_lessons()[0].status=='hipotesis'
        assert m.get_architecture_state('C3') is None
    finally:m.close()
    with pytest.raises(FileExistsError):recover_expertise(record,db)
    assert db.exists()
