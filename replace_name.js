function replaceNameInComments() {
  const notes = document.querySelectorAll('font');
  const oldName = 'Lastname Incorrectname';
    const newName = 'Lastname Correctname';
  if (notes.length === 0) {
    console.log('Comments has not been found');
    return;
  }
  
  let replacements = 0;
  
  notes.forEach(note => {
      const noteText = note.textContent || note.innerText;
      if (noteText.includes(oldName)) {
        note.innerHTML = note.innerHTML.replace(new RegExp(oldName, 'g'), newName);
        replacements++;
      }
  });
  
  console.log(`Replaced ${replacements} in your comments`);
}

replaceNameInComments();
