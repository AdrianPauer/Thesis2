async function load() {
  // Load main data and group by debunk_text (ignore existing group ids)
  const dataUrl = '../data/stripped_final_data.json';
  try {
    const resp = await fetch(dataUrl);
    const dataJson = await resp.json();

    const keys = Object.keys(dataJson).sort((a,b)=>Number(a)-Number(b));
    const items = keys.map(k=>({id:k, ...dataJson[k]}));

    window._items = items;
    render(items);
  } catch(e){
    document.getElementById('list').innerText = 'Failed to load data: '+e;
  }
}

function shortText(t, n=120){
  if(!t) return '';
  return (t.length > n) ? t.slice(0, n) + '...' : t;
}

function makeCard(item){
  const tpl = document.getElementById('card-template');
  const node = tpl.content.cloneNode(true);
  node.querySelector('.id').textContent = 'Post #' + item.id;

  // show image if exists
  const img = node.querySelector('.thumb');
  const filename = '../images/post_' + item.id + '_img.jpg';
  img.src = filename;
  img.onerror = () => { img.style.display = 'none'; };

  // render all fields (preserve original keys and values), one field per row
  const right = node.querySelector('.right');
  right.innerHTML = '';
  const keys = Object.keys(item);
  for(const k of keys){
    if(k === 'id') continue;
    const field = document.createElement('div');
    field.className = 'field';
    const label = document.createElement('span');
    // keep key name exactly as in data and bold it
    label.innerHTML = '<strong>' + k + '</strong>' + ': ';
    const value = document.createElement('pre');
    value.textContent = (item[k] === null) ? '' : item[k];
    field.appendChild(label);
    field.appendChild(value);
    right.appendChild(field);
  }

  return node;
}

function render(list){
  const container = document.getElementById('list');
  container.innerHTML = '';

  // Group items by debunk_text; empty/null debunk_text go into 'No debunk_text'
  const groups = {};
  for(const it of list){
    const raw = (it.debunk_text === null || it.debunk_text === undefined || it.debunk_text === '') ? '<<NO_DEBUNK_TEXT>>' : it.debunk_text;
    const g = raw;
    if(!groups[g]) groups[g] = [];
    groups[g].push(it);
  }

  // sort groups by size (largest first)
  const groupKeys = Object.keys(groups).sort((a,b)=> groups[b].length - groups[a].length);

  for(const gk of groupKeys){
    const section = document.createElement('div');
    section.className = 'group-section';
    const header = document.createElement('h2');
    const label = (gk === '<<NO_DEBUNK_TEXT>>') ? 'No debunk_text' : shortText(gk, 180);
    header.textContent = label + ' (' + groups[gk].length + ')';
    section.appendChild(header);

    const row = document.createElement('div');
    row.className = 'group-row';
    for(const it of groups[gk]){
      row.appendChild(makeCard(it));
    }

    section.appendChild(row);
    container.appendChild(section);
  }
}

function setupSearch(){
  const input = document.getElementById('search');
  input.addEventListener('input', ()=>{
    const q = input.value.trim().toLowerCase();
    const filtered = window._items.filter(it=>{
      // search across all string fields
      return (!q) || Object.values(it).some(v => (v||'').toString().toLowerCase().includes(q));
    });
    render(filtered);
  });
}

window.addEventListener('load', ()=>{ load().then(setupSearch); });
