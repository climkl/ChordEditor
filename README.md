# Chord Editor

A vibe-coded visual editor for Chord Pro format.


## Import formats

- **ChordPro (`.cho`, `.chopro`, `.chordpro`)** A markup format that can be used in other applications. Songs are saved in this format.
- **Text (`.txt`)**: Import raw text lyrics, e.g. downloaded from CCLI lyrics.
- **Word (`.docx`)**: Import text lyrics in documents.
- **PDF (`.pdf`):** Imports lyrics and chords. A best effort at visually matching chord positions with lyrics, hence requires checking after import.

Drag and drop into the import box works!

## Editing

### <u>Adding Sections</u>

Click **Add section** at a section divider.  
![Add section button](resources/add-section.png)

Hover over a section and click **Remove section** to remove its heading and contents.  
![Remove section button](resources/remove-section.png)

### <u>Adding Lyrics / Lines</u>

Click the **+** in the left gutter to add a line, then type your lyrics.  
![Add lyric line button](resources/add-line.png)

Drag the handle beside a lyric line to move it.  
![Drag handle beside a lyric line](resources/drag-line.png)

Hover over a line and click **Remove line**.  
![Remove line button](resources/remove-line.png)

### <u>Adding Chords</u>

Click above the highlight character where you want the chord, type its name, and press **Enter**.  
<img src="resources/add-chord.png" alt="Choose a chord position above the lyrics" width="90" height="74">
<img src="resources/add-chord_2.png" alt="Chord placed above the lyrics" width="90" height="74">


Drag a chord to modify its position.  
![Dragging a chord to a new position](resources/drag-chord.png)

To make a chord-only line, add chords to a blank line without typing lyrics. Bars are accepted too.  
![Chord-Only Line](resources/chord-only.png)  
On hitting **enter**, it will automatically register as a chord-only line.  
![Chord-Line Bar](resources/chord-line-bar.png)  

### <u>Key and Transpose</u>

![Key field and transpose controls](resources/key-tranpose.png)

Set the song's key in the input field.

Then use the **−** and **+** transpose controls to shift the
chords and key. Changing the key field alone does not transpose the chords.

Enharmonic button is used to prefer flats or sharps for chords. E.g. Gb vs F#.

### <u>Smart Copy</u>
You can copy chords from one section to another. A helpful use case is to copy chords from verse 1 to the other verses. Naturally, it will not be 100% accurate, but it will save some time. After copying, you can simply drag the chords around to fine tune it. 

To use smart copy, **right-click** anywhere in a blank space inside a section > Smart Copy Section Chords To > select the desired Verse.

![SmartCopy](resources/smart-copy.png)

## Source Editing

If you know what you are doing, and understand ChordPro markup syntax, you can use **Source** to edit the raw text file.

![Source editing button](resources/source.png)

## Export

![Export button](resources/export.png)

Select the desired layout and press **Export PDF**.  
![Export options](resources/export-options.png)