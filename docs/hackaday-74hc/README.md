# Publishing a hardware project on Hackaday.io

Use [74HC-Chiptune](https://hackaday.io/project/207805-74hc-chiptune-from-a-scale-to-a-drum-machine) as a worked example. For updates, open project **207805**, save the current text and links, then use its edit controls.

## 1. Match each claim to evidence

Sort by publication time with time zone. Keep original IDs, here **28 to 01**. Expand the [film map](../psg/index/map.csv) with these fields.

| Field | What to capture |
|---|---|
| Recording | Date, clip ID, timecode, audible change and visible control or wiring |
| Version | Board markings, terminal command, program revision, configuration and ROM hash when known |
| Explanation | What changed since the previous build, the register write and the expected sound |
| Evidence | Builder confirmation, observation, measurement, calculation or unresolved inference |
| Public sources | Matching YouTube upload, versioned code, wiring table and photo credit |

Label related edits separately and identify the recording used for timecodes. Link the [original source](https://github.com/denjhang/74HC-Chiptune) beside each experiment. Verify paths at a pinned commit. Use [archived copies](../psg/ref) for missing revisions.

For this build the owner confirmed a CJMCU FT232H bridge, banks of 161 counters for division and addressing, SST39SF010 or SST39SF040 Flash, and a 7524 output stage. HC and LS parts were mixed. A directory name cannot identify a working board. Count schematic endpoints separately from physical jumpers.

## 2. Publish each section separately

| Surface | What the reader should find |
|---|---|
| Header and [gallery](https://hackaday.io/project/207805/gallery) | A wide shot behind the title, a distinct cover showing the first experiment, then close-ups. Check the crop and text contrast. |
| Summary and links | Describe one audible change. Put the [YouTube channel](https://www.youtube.com/@denjhang316), main repository and historical archive in the sidebar. |
| [Details](https://hackaday.io/project/207805-74hc-chiptune-from-a-scale-to-a-drum-machine/details) | Lead with direct demos and a captioned photo so they appear in the homepage preview. For each revision, give pitch resolution, waveform choices, registers, full wiring tables and changes to the PC player. |
| Components | Give quantities with units. One counter bank can contain several ICs. Identify alternative parts explicitly. |
| [Logs](https://hackaday.io/project/207805/log/254266-sixteen-days-on-the-bench-from-a-scale-to-a-drum-loop) | Group dated experiments around what changed, what to listen for and what remains uncertain. |
| [Instructions](https://hackaday.io/project/207805/instructions) | Start with one offline experiment, its expected numbers and a comparison with the recording. List remaining bench checks. |
| Files | Upload a tested ZIP, write extraction instructions and save the file list. Check the rendered description for filenames converted to URLs. |

Use material cleared for publication. Keep credits and licenses. Link third-party sources. Check frames and archives for private paths, identifiers, credentials and unrelated files.

## 3. Handle editor and upload failures

**Long articles.** Keep full and compact HTML locally. A long save ended at W13. Shortening repeated prose to a 59,911-byte draft preserved W01–W19, both pin tables and the credits. Capacity may vary. Switch back to visual mode, make a small edit if needed to synchronize the editor and verify the text. After a timeout, reload the published page before retrying.

**Windows file picker.** If a browser click focuses the upload control without opening a dialog, the following sequence worked here with Python and pywin32.

1. Show the intended tab. Match its title and upload control on the physical screen. DPI scaling can shift coordinates.
2. Click that control using `win32api.SetCursorPos` and `mouse_event` for left down and up. Verify a new foreground `#32770` Open dialog and its owner with `GetForegroundWindow` and `GetWindow(hwnd, GW_OWNER)`.
3. Check the file hash. Locate the filename **Edit** and **Open** button again each time. Their IDs here were `1148` and `1`. Set the absolute path with `WM_SETTEXT` and read it back with `WM_GETTEXT`. Stop on any mismatch in owner, focus, controls or path.
4. Click Open. Wait for the thumbnail or expected filename and size. Save that section and reopen the project.

## 4. Verify the release

- [ ] Inspect the homepage and full article separately. Scroll through lazy-loaded images. Check the last table, credits, code indentation and every link destination.
- [ ] Compare the published page with the local draft. The reference article had 28 cues, 16 distinct YouTube demos, 14 images, 32 tables and 319 rows including headers.
- [ ] Check the gallery and section counts. This release had four photographs, one ZIP, five component groups, one log with three dated entries and one instruction with three checks.
- [ ] Test the download. If it opens a new tab, watch that tab. A download event establishes that the transfer started. Compare the downloaded hash with the upload hash to verify the bytes.
- [ ] Record URLs, access level and gaps. This run verified download initiation in a signed-in browser. The downloaded copy was not independently hashed.

### Repeat the offline test

Download [74HC-Chiptune.zip](https://cdn.hackaday.io/files/2078058890729120/74HC-Chiptune.zip). From its containing directory in PowerShell, use Python 3.9 or newer.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\74HC-Chiptune.zip
Expand-Archive -LiteralPath .\74HC-Chiptune.zip -DestinationPath .\bench-test
python .\bench-test\replay.py --out .\bench-test\reconstructed
```

The upload SHA-256 was `3c39637fdc99810c07f82753cf86a1a65243f5095c69cfb172e5fb1d68143ae3`. Open `bench-test/index.html` for the diary. Expect four synthesized WAVs and a write list. Pages `3C` and `12` give 112 and 28 high samples out of 256. Compare the [page hashes](../psg/index/pages.csv) and [recorded measurements](../psg/index/wave.csv) separately. The offline calculation requires no USB hardware.
