async function load() {
  // Load main data and grouping info, then merge groups into items
  const dataUrl = '../data/stripped_final_data.json';
  const groupUrl = '../analyzed_grouped.json';
  try {
    const [respData, respGroups] = await Promise.all([fetch(dataUrl), fetch(groupUrl)]);
    const dataJson = await respData.json();
    const groupsJson = await respGroups.json();

    const keys = Object.keys(dataJson).sort((a,b)=>Number(a)-Number(b));
    const items = keys.map(k=>({id:k, ...dataJson[k], group: (groupsJson[k] && groupsJson[k].group) ? groupsJson[k].group : null }));

    window._items = items;
    render(items);
  } catch(e){
    document.getElementById('list').innerText = 'Failed to load data: '+e;
  }
}

function makeCard(item){
  const tpl = document.getElementById('card-template');
  const node = tpl.content.cloneNode(true);
  node.querySelector('.id').textContent = 'Post #' + item.id + (item.group ? ' (group ' + item.group + ')' : '');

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

  // Group items by 'group' attribute; items with null group go into 'ungrouped'
  const groups = {};
  for(const it of list){
    const g = (it.group === null || it.group === undefined) ? 'ungrouped' : String(it.group);
    if(!groups[g]) groups[g] = [];
    groups[g].push(it);
  }

  // sort group keys numerically when possible, keep 'ungrouped' last
  const groupKeys = Object.keys(groups).filter(k=>k!=='ungrouped').sort((a,b)=>Number(a)-Number(b));
  if(groups['ungrouped']) groupKeys.push('ungrouped');

  for(const gk of groupKeys){
    const section = document.createElement('div');
    section.className = 'group-section';
    const header = document.createElement('h2');
    header.textContent = (gk === 'ungrouped') ? 'Ungrouped' : 'Group ' + gk;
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
