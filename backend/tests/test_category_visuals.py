import base64
import json
from io import BytesIO
from PIL import Image


def logo(width=500, height=250):
    output = BytesIO()
    Image.new('RGBA', (width,height), (20,130,230,255)).save(output,format='PNG')
    return 'data:image/png;base64,'+base64.b64encode(output.getvalue()).decode('ascii')


def test_category_defaults_and_custom_logo_lifecycle(client):
    categories = client.get('/api/categories').json()
    assert next(c for c in categories if c['name']=='Groceries')['icon']=='cart'
    assert next(c for c in categories if c['name']=='Health')['icon']=='medical'
    payload={'name':'Phone bill','icon':'phone','color':'#2563eb','image_data':logo()}
    response=client.post('/api/categories',json=payload)
    assert response.status_code==201, response.text
    created=response.json()
    picture=Image.open(BytesIO(base64.b64decode(created['image_data'].split(',')[1])))
    assert picture.size==(256,128)
    assert picture.format=='PNG'
    assert next(c for c in client.get('/api/bootstrap').json()['categories'] if c['id']==created['id'])['image_data']==created['image_data']
    response=client.put(f"/api/categories/{created['id']}",json={**payload,'image_data':None,'icon':'wifi'})
    assert response.status_code==200
    assert response.json()['image_data'] is None
    assert response.json()['icon']=='wifi'


def test_invalid_images_rejected_without_creating_category(client):
    count=len(client.get('/api/categories').json())
    for image in ['data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=', 'https://example.com/logo.png', 'data:image/png;base64,bm90IGEgcG5n', 'data:image/png;base64,!!!!']:
        response=client.post('/api/categories',json={'name':'Invalid','image_data':image})
        assert response.status_code==422,response.text
    assert client.post('/api/categories',json={'name':'Invalid','icon':'unknown'}).status_code==422
    assert len(client.get('/api/categories').json())==count


def test_category_logos_survive_backup_and_old_backups_restore(client):
    created=client.post('/api/categories',json={'name':'Drei','icon':'phone','image_data':logo()}).json()
    backup=client.get('/api/export/json').json()
    assert backup['version']==9
    response=client.post('/api/restore?confirm=true',files={'file':('logo-backup.json',json.dumps(backup))})
    assert response.status_code==200,response.text
    restored=next(c for c in client.get('/api/categories').json() if c['id']==created['id'])
    assert restored['image_data']==created['image_data']
    backup['version']=2
    for category in backup['tables']['categories']:
        del category['icon']
        del category['image_data']
    response=client.post('/api/restore?confirm=true',files={'file':('older-backup.json',json.dumps(backup))})
    assert response.status_code==200,response.text
    assert next(c for c in client.get('/api/categories').json() if c['name']=='Groceries')['icon']=='cart'
