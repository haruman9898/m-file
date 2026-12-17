import sys
from PIL import Image
B='/home/user/m-file/prototype/player-rebuild/'
for v in ['front','right','back','left']:
    ims=[Image.open(B+f'input/{v}.png').convert('RGB'),Image.open(B+f'renders/{v}_white.png').convert('RGB'),Image.open(B+f'renders/{v}_clay.png').convert('RGB'),Image.open(B+f'renders/{v}_dusk.png').convert('RGB')]
    W=560;H=1120
    s=Image.new('RGB',(W*4,H),'white')
    for i,im in enumerate(ims): s.paste(im.resize((W,H)),(i*W,0))
    s.save(B+f'renders/review/sheet_{v}.png')
