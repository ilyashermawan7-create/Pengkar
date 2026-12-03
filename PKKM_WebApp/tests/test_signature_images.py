import base64,io,unittest
from PIL import Image,ImageDraw
from signature_images import normalize_signature
class SignatureImageTests(unittest.TestCase):
 def data(self,image,format='PNG',**kwargs):
  out=io.BytesIO();image.save(out,format=format,**kwargs)
  return 'data:image/'+('jpeg' if format=='JPEG' else 'png')+';base64,'+base64.b64encode(out.getvalue()).decode()
 def test_blank_transparent_and_invalid_formats_are_rejected(self):
  for image in [Image.new('RGB',(200,100),'white'),Image.new('RGBA',(200,100),(0,0,0,0))]:
   with self.assertRaises(ValueError):normalize_signature(self.data(image))
  for value in ['data:image/svg+xml;base64,'+base64.b64encode(b'<svg/>').decode(),'data:image/png;base64,broken!']:
   with self.assertRaises(ValueError):normalize_signature(value)
 def test_oversize_input_and_resolution_are_rejected(self):
  with self.assertRaises(ValueError):normalize_signature('data:image/png;base64,'+base64.b64encode(b'x'*(2*1024*1024+1)).decode())
  with self.assertRaises(ValueError):normalize_signature(self.data(Image.new('RGB',(4200,100),'white')))
 def test_jpeg_is_normalized_without_exif(self):
  image=Image.new('RGB',(600,250),'white');ImageDraw.Draw(image).line([(20,200),(150,20),(220,210),(580,30)],fill='black',width=5)
  exif=Image.Exif();exif[315]='Private metadata'
  data,checksum=normalize_signature(self.data(image,'JPEG',exif=exif))
  import hashlib
  self.assertEqual(checksum,hashlib.sha256(data).hexdigest())
  decoded=Image.open(io.BytesIO(data));self.assertEqual(decoded.format,'PNG');self.assertFalse(decoded.getexif());self.assertLessEqual(len(data),256*1024)
