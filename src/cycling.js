// One symbol per rider, at the milestones John reported in his emails.
function cyclingStory(story, text, albumLink=''){
 const {title, dates, body, rules, quote, result, milestones}=story;
 const rows=milestones.map(({label,distance,riders,note='',quote},i)=>{
  if(!Number.isSafeInteger(riders)||riders<1)return '';
  const finish=i===milestones.length-1;
  const count=riders===1?'1 rider':riders+' riders';
  return `<details${finish?' open':''}>
   <summary aria-label="${text(label)}, ${text(distance)}, ${count} left">
    <span>${text(label)}<em>${text(distance)}</em></span>
    <span class="peloton" aria-hidden="true">${'<i></i>'.repeat(riders)}</span>
    <strong>${riders}</strong>
   </summary>
   <div class="rideLetter">${text(note)}<blockquote>“${text(quote)}”</blockquote></div>
  </details>`
 }).join('');
 return `<section class="cyclingStory" aria-label="${text(title)}">
  <div class="rideCopy">
   <div class="rideDates">${text(dates)}</div>
   <h2>${text(title)}</h2>
   <p>${text(body)}</p>
   <blockquote>“${text(quote)}”<cite>John</cite></blockquote>
   <p>${text(rules)}</p>
   <p class="rideResult">${text(result)}</p>${albumLink}
  </div>
  <figure class="rideChart">
   <figcaption><span>Milestone</span><span class="rideKey"><i></i> John</span><span>Riders left</span></figcaption>
   ${rows}
  </figure>
 </section>`
}
