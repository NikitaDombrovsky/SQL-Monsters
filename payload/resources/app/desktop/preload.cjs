const {contextBridge, ipcRenderer} = require('electron');
const call = (action, profile, mission, sql, replay=false) => ipcRenderer.invoke('expedition',{action,profile,mission,sql,replay});
contextBridge.exposeInMainWorld('expedition',{
  demonstrate: (mission,variant,run) => call('demonstrate',null,mission,{variant,run}),
  rescue: (...args) => call('rescue',...args),
  catalogue: (...args) => call('catalogue',...args),
  reference: (...args) => call('reference',...args),
  craft: (...args) => call('craft',...args),
  use_tool: (...args) => call('use_tool',...args),
  contracts: profile => call('contracts',profile),
  contractPreview: (...args) => call('contract_preview',...args),
  contractSubmit: (...args) => call('contract_submit',...args),
  nursery: profile => call('nursery',profile),
  hatch: (profile,id) => call('hatch',profile,null,id),
  train: (profile,id) => call('train',profile,null,id),
  atlas: (profile,filters) => call('atlas',profile,null,filters),
  craftAtlas: (profile,kind,data) => call('atlas_craft',profile,kind,data),
  islandsOpen: (profile,practice) => call('islands_open',profile,null,{practice}),
  islandsPreview: (profile,id,practice,query) => call('islands_preview',profile,id,{practice,query}),
  islandsSubmit: (profile,id,practice,query) => call('islands_submit',profile,id,{practice,query}),
  route: profile => call('route',profile),
  profiles: () => call('profiles'),
  create: profile => call('create',profile),
  open: (profile,mission,sql,replay) => call('open',profile,mission,sql,replay),
  encounter: (...args) => call('encounter',...args),
  exercise: (...args) => call('exercise',...args),
  preview: (...args) => call('preview',...args),
  submit: (...args) => call('submit',...args)
});
