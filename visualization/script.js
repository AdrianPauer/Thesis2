async function load() {
  // Load only analyzed_grouped.json and use it as the single data source
  const srcUrl = '../analyzed_grouped.json';
  try {
    const resp = await fetch(srcUrl);
    const dataJson = await resp.json();

    const keys = Object.keys(dataJson).sort((a,b)=>Number(a)-Number(b));
    const items = keys.map(k=>{
      const entry = dataJson[k];
      // pick common fields and preserve group id and original ID from this file
      return {
        id: k,
        original_id: (entry.ID !== undefined) ? entry.ID : (entry.id !== undefined ? entry.id : null),
        url: entry.url ?? null,
        debunk_text: entry.debunk_text ?? null,
        post_text: entry.post_text ?? null,
        image_ocr: entry.image_ocr ?? null,
        image_description: entry.image_description ?? null,
        group: entry.group ?? null
      };
    });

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
  // include group in card title if available
  node.querySelector('.id').textContent = 'Post #' + item.id + (item.group ? ' (group ' + item.group + ')' : '');

  // show image if exists
  const img = node.querySelector('.thumb');
  // prefer original_id from analyzed_grouped.json when assigning image filename
  const imgId = (item.original_id !== null && item.original_id !== undefined && item.original_id !== '') ? item.original_id : item.id;
  const filename = '../images/post_' + imgId + '_img.jpg';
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

    // determine unique group ids inside this debunk_text cluster
    const groupIds = Array.from(new Set(groups[gk].map(it=>it.group).filter(g=>g!==null && g!==undefined)));
    let groupInfo = '';
    if(groupIds.length === 1){
      groupInfo = ' — group ' + groupIds[0];
    } else if(groupIds.length > 1){
      groupInfo = ' — groups: ' + groupIds.join(',');
    } else {
      groupInfo = '';
    }

    header.textContent = label + ' (' + groups[gk].length + ')' + groupInfo;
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
