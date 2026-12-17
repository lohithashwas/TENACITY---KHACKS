# Saved result format (schema 1.0)

Every examination session is saved by the acquisition software in its own folder under `data/results/`.
A processing or diagnosis module should start from **`data/results/index.jsonl`** (one line per saved session) or
simply scan the folders, and read **`result.json`** in each. Nothing else needs to be parsed to find the data.

```
data/results/
  index.jsonl                      one JSON line per saved session (session_id, exam, status, patient_id, ended_at, result path)
  <session_id>/
    result.json                    the record (this document)
    summary.txt                    the same in plain words for a person
    images/
      <label>.jpg                  accepted picture, cropped to the region of interest (mouth, tongue, both eyes, one eye)
      <label>_full.jpg             the full camera frame it was cropped from
    data/
      breathing.json               full breathing record: signal series, every counted breath, pace
      eye_calibration.json         how well gaze was calibrated, per calibration dot
    attempts/                      every try including rejected ones (<label>_try<n>.json with its quality numbers)
```

Images are **not mirrored**: they are what the camera saw, so the patient's left side is on the right of the picture.

## result.json

| field | meaning |
|---|---|
| `schema_version` | `"1.0"`. Changes only when fields are removed or change meaning. New fields may be added without a version change. |
| `session_id` | unique id of this examination session (also the folder name) |
| `patient_id` | text typed by staff before the exam, or `null`. The software does not check it. |
| `triage_reason` | symptom/triage pathway selected or detected before exams (e.g. `fever`, `chest_heart`, `all`), or `null` |
| `interview` | linked Sahaaya voice intake summary (`interview_id`, `file`, `language`, `matched_categories`, `matched_keywords`, `emergency_escalated`, `handover_summary`), or `null`; full JSON copied to `data/interview.json` |
| `exam` | `{"id", "title"}`; ids: `oral`, `mouth`, `tongue`, `breathing`, `eye`, `ecg`, `camera_check` |
| `status` | `"completed"` (every step done) or `"partial"` (ended early, stopped, or a step was skipped or not reached) |
| `ended_reason` | `completed`, `patient_ended`, `stopped` |
| `started_at`, `ended_at`, `duration_s` | local time (ISO 8601 with offset) and length in seconds |
| `consent` | `{"given": bool, "at": time}` as recorded when the patient pressed "I agree and start" |
| `software` | name and version that produced the record |
| `steps[]` | `{"id","title","output","status","note","rejected_captures","broken_holds","seconds"}`. `status` is `completed`, `skipped` or `not_done`. `output` names the image or measurement the step produces. `note: "timeout_fallback"` means the picture was taken after the time limit without confirming the gaze. |
| `images[]` | one per accepted picture, see below |
| `measurements[]` | non-image data, see below |
| `flags[]` | short machine-readable warnings, see below |
| `staff_assist[]` | each time the patient pressed Call staff: `{"id","requested_at","step","status"}` |
| `supabase_uploads` | optional automatic upload summary (`status`, `uploads[]` with `storage_path`, `input_label`, `job_status`, `job_id`, and `errors[]`) |
| `notes[]` | fixed statements for readers, for example that nothing here is a diagnosis |
| `configuration` | every threshold and setting in force when the record was made (for traceability) |

### images[]

```json
{
  "label": "both_centre",
  "step": "centre",
  "file": "images/both_centre.jpg",
  "full_frame_file": "images/both_centre_full.jpg",
  "attempt": 1,
  "quality": {"brightness": 118.2, "contrast": 41.0, "sharpness": 96.3},
  "quality_ok": true,
  "note": null,
  "details": { "...": "the full per-attempt record: region box in pixels, frame size, eye openness, gaze, target, calibration error, ..." }
}
```

* `quality_ok: false` means the picture failed the quality limits but was kept (after several tries, or after a timeout) so
  the patient was not stuck. **Treat these with care.** The quality numbers are measured on the crop resized to 256 px wide.
* `label` values: `ecg_placement` (photo of the chest with the electrodes in place), `mouth`, `tongue`, `both_centre`, `both_left`, `both_right`, `both_up`, `both_down`, `left_eye`, `right_eye`.
  `left_eye` and `right_eye` are the **patient's own** left and right eyes. Individual-eye pictures are crops from a frame
  showing both eyes; they are not captured one eye at a time.
* For eye pictures, `details.gaze_verified` says whether the software confirmed that the patient was looking at the target.
  `details.target` is the dot position as a fraction of the screen (x right, y down). `details.gaze` is the estimated gaze in the same units.

### measurements[]

* `type: "breathing"`: `guided_cycles`, `camera_counted_cycles`, `camera_rate_per_min_estimate`, `pace_in_s`, `pace_out_s`,
  `paused_s`, `verified`. The **camera count is an estimate of visible chest movement, not a validated respiratory rate.**
  `verified` is true when the camera count was within 2 of the guided count. `data/breathing.json` holds the whole signal
  (`series.t`, `series.v`, in exercise seconds, pauses removed), the list of `breaths` (time and interval) and the pace used.
  `pulse_oximeter: "not connected"` until that device is added.
* `type: "eye_gaze_calibration"`: `verified`, `mean_error_fraction_of_screen`, `points_used`, `points_total`.
  If not verified, gaze-related fields on the eye pictures are not reliable.

* `type: "ecg"`: `mode` (`"chest"` or `"limbs"`), `recorded` (false until an ECG device is connected), `device`, `simulated`, `duration_s`, `sample_rate_hz`,
  `units`, `leads`, `placement_confirmed_by_camera`, `trigger` (backend trigger timestamps and `data/ecg_triggers.jsonl` reference). `data/ecg.json` holds the waveform (`waveform.leads.<name>` arrays) when
  recorded, and the placement (`placement.<RA|LA|LL>`: colour, body site, where the camera found it).
  **The camera confirms where the electrodes are; only the device knows electrical contact and signal quality.**
  If `simulated` is true the numbers are fake test data, never a measurement.

### flags[]

| flag | meaning |
|---|---|
| `ended_early` | the patient or staff pressed "End and save" |
| `incomplete` | some steps were not reached or were skipped |
| `step_skipped:<step_id>` | that step was skipped |
| `image_quality_below_limit:<label>` | picture kept although it failed the quality limits |
| `gaze_not_verified` | eye gaze calibration did not reach the required accuracy |
| `gaze_not_confirmed:<label>` | this eye picture was taken without confirming where the patient was looking |
| `taken_after_timeout:<label>` | taken automatically after the time limit |
| `breathing_not_verified` | the camera could not confirm the breath count |
| `ecg_not_recorded` | electrode placement was confirmed but no ECG was recorded (device not connected) |
| `ecg_simulated_test_data` | the ECG data is simulated test data |
| `staff_called` | the patient pressed Call staff at least once |

## Reading it

```python
from phcc.results import list_results, load_result

for row in list_results("data/results"):          # reads index.jsonl
    rec = load_result("data/results/" + row["session_id"])   # adds absolute image / data paths
    for img in rec["images"]:
        print(img["label"], img["path"], img["quality_ok"])
```

`python -m phcc.results` prints the list of saved sessions.

## Privacy

These folders contain pictures of patients. Keep them on an access-controlled disk. Decide the retention period before use;
rejected attempts in `attempts/` are kept as well.

## About `example_result.json`

It was produced by the automated tests from a **synthetic** picture and an ended-early eye session, to show the shape of
the file. The numbers (for example sharpness) are not realistic; a real session folder from your station will be more useful.
