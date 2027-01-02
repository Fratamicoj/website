// Each view scrolls in its own document, including the seasonal map.
function addBackToTop(){
 const header=document.querySelector('header');
 const button=document.createElement('button');
 button.id='backToTop';
 button.type='button';
 button.title='Back to top';
 button.setAttribute('aria-label',button.title);
 button.innerHTML=icon('up');
 function update(){
  const hide=window.scrollY<window.innerHeight;
  if(button.hidden!==hide)button.hidden=hide
 }
 button.onclick=()=>{
  header.querySelector('.brand').focus({preventScroll:true});
  const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  window.scrollTo({top:0,behavior:reduce?'instant':'smooth'})
 };
 update();
 header.append(button);
 window.addEventListener('scroll',update,{passive:true});
 window.addEventListener('resize',update)
}
addBackToTop();
