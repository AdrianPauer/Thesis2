async function load() {
  // Load only analyzed_grouped.json and use it as the single data source
  const srcUrl = '../analyzed_grouped.json';
  try {
    const resp = await fetch(srcUrl);
    const dataJson = await resp.json();

    const keys = Object.keys(dataJson).sort((a,b)=>Number(a)-Number(b));
    const items = keys.map(k=>{
      const entry = dataJson[k];
      // pick common fields and preserve group id and image_id from this file
      return {
        id: k,
        image_id: entry.image_id ?? null,
        url: entry.url ?? null,
        debunk_text: entry.debunk_text ?? null,
        post_text: entry.post_text ?? null,
        image_ocr: entry.image_ocr ?? null,
        image_description: entry.image_description ?? null,
        group: entry.final_group ?? null
      };
    });

    console.log('Loaded ' + items.length + ' items');
    console.log('First item:', items[0]);
    window._items = items;
    render(items);
  } catch(e){
    console.error('Load error:', e);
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
  // include image_id and final_group in card title
  const imageIdLabel = (item.image_id !== null && item.image_id !== undefined) ? item.image_id : 'N/A';
  const groupLabel = (item.group !== null && item.group !== undefined) ? item.group : 'N/A';
  const titleElem = node.querySelector('.id');
  titleElem.textContent = 'Image #' + imageIdLabel + ' | Group #' + groupLabel;

  // show image if exists
  const img = node.querySelector('.thumb');
  // use image_id from analyzed_grouped.json to construct the image filename
  const imgId = (item.image_id !== null && item.image_id !== undefined && item.image_id !== '') ? item.image_id : item.id;
  const filename = '../images/post_' + imgId + '_img.jpg';
  img.src = filename;
  img.onerror = () => { img.style.display = 'none'; };

  // render all fields (preserve original keys and values), one field per row
  const right = node.querySelector('.right');
  const fieldsContainer = document.createElement('div');
  fieldsContainer.className = 'fields';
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
    fieldsContainer.appendChild(field);
  }
  right.appendChild(fieldsContainer);

  return node;
}

function render(list){
  const container = document.getElementById('list');
  container.innerHTML = '';

  // Group items by final_group
  const groups = {};
  for(const it of list){
    const g = (it.group !== null && it.group !== undefined) ? String(it.group) : 'UNGROUPED';
    if(!groups[g]) groups[g] = [];
    groups[g].push(it);
  }

  // sort groups by size (largest first), UNGROUPED last
  const groupKeys = Object.keys(groups).sort((a,b)=>{
    if(a === 'UNGROUPED') return 1;
    if(b === 'UNGROUPED') return -1;
    return groups[b].length - groups[a].length;
  });

  for(const gk of groupKeys){
    const section = document.createElement('div');
    section.className = 'group-section';
    const header = document.createElement('h2');
    const label = (gk === 'UNGROUPED') ? 'Ungrouped' : 'Group ' + gk;

    header.textContent = label + ' (' + groups[gk].length + ' items)';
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
