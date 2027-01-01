"""One strict scalar action grammar, shared by single and batch callers."""
SCALAR_SCHEMA = {'type':'object','additionalProperties':False,
    'properties':{'summary':{'type':'string'},
        'clarification':{'type':['string','null']},
        'actions':{'type':'array','maxItems':1,'items':{'type':'object',
            'additionalProperties':False,'properties':{
                'kind':{'type':'string','enum':['set_param']},
                'block':{'type':'string'},'instance':{'type':'integer','enum':[1]},
                'param':{'type':'string'},'value':{'type':'number'},'reason':{'type':'string'}},
            'required':['kind','block','instance','param','value','reason']}}},
    'required':['summary','clarification','actions']}
