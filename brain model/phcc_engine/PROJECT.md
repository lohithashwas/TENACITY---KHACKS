# PHCC Clinical Intelligence Engine

## Project Discussion Notes -- Current Design

**Document status:** Working specification\
**Last updated:** 18 December 2026\
**Scope:** Image-classification inputs, image interpretation decisions,
patient-history retrieval approach, proposed intelligence architecture,
report outputs, and development hardware.

------------------------------------------------------------------------

## 1. Project objective

The PHCC system has six existing image-classification models. The next
development task is to design a **Clinical Intelligence and Report
Generation Engine** that can combine:

-   Outputs from the six image-classification models.
-   The original examination images.
-   The patient's consultation/conversation summary.
-   Relevant historical patient information.
-   Medical knowledge and clinical guidelines (integration approach
    previously selected, to be specified further).

The engine should produce three separately structured summaries for
different audiences:

1.  **Doctor report** -- clinically detailed information to support
    professional review.
2.  **Healthcare worker report** -- practical examination observations,
    warning signs and next steps.
3.  **Patient report** -- understandable, plain-language explanation and
    follow-up guidance.

The purpose is to organize and contextualize information for clinical
review. AI-generated observations must not be presented as confirmed
diagnoses.

## 2. Existing image-classification models

The following six models are available in the current image-processing
pipeline.

### 2.1 Tongue Analysis Model

**Number of classes:** 21

  Model label     Display label
  --------------- -----------------------------------
  `jiankangshe`   Healthy Tongue
  `botaishe`      Thin Tongue Coating
  `hongshe`       Red Tongue
  `zishe`         Purple Tongue
  `pangdashe`     Enlarged Tongue
  `shoushe`       Thin Tongue
  `hongdianshe`   Red-Spotted Tongue
  `liewenshe`     Cracked Tongue
  `chihenshe`     Tooth-Marked Tongue
  `baitaishe`     White Tongue Coating
  `huangtaishe`   Yellow Tongue Coating
  `heitaishe`     Black Tongue Coating
  `huataishe`     Slippery Tongue Coating
  `shenquao`      Kidney-Area Depression
  `shenqutu`      Kidney-Area Protrusion
  `gandanao`      Liver-Gallbladder Area Depression
  `gandantu`      Liver-Gallbladder Area Protrusion
  `piweiao`       Spleen-Stomach Area Depression
  `piweitu`       Spleen-Stomach Area Protrusion
  `xinfeiao`      Heart-Lung Area Depression
  `xinfeitu`      Heart-Lung Area Protrusion

### 2.2 Skin Disease Classification Model

**Number of classes:** 22

  Model label
  ---------------------
  Acne
  Actinic Keratosis
  Benign Tumors
  Bullous
  Candidiasis
  Drug Eruption
  Eczema
  Infestations Bites
  Lichen
  Lupus
  Moles
  Psoriasis
  Rosacea
  Seborrh Keratoses
  Skin Cancer
  Sun Sunlight Damage
  Tinea
  Unknown Normal
  Vascular Tumors
  Vasculitis
  Vitiligo
  Warts

### 2.3 Burn / Injury Classification Model

**Number of classes:** 3

  Model label
  -------------
  `burn`
  `contusion`
  `wound`

### 2.4 Wound Analysis Model (WILLIE-MINI)

**Number of classes:** 5

  Model label
  -------------
  `diabetic`
  `no_wound`
  `pressure`
  `surgical`
  `venous`

### 2.5 Retinal Analysis Model (APTOS)

**Number of classes:** 5

  Model label          Display label
  -------------------- ------------------------------------
  `No DR`              No Diabetic Retinopathy
  `Mild DR`            Mild Diabetic Retinopathy
  `Moderate DR`        Moderate Diabetic Retinopathy
  `Severe DR`          Severe Diabetic Retinopathy
  `Proliferative DR`   Proliferative Diabetic Retinopathy

### 2.6 External Eye Analysis Model

**Number of classes:** 4

  Model label
  ------------------
  `cataract`
  `conjunctivitis`
  `eyelid`
  `normal`

**Total:** 6 classification models and 60 class labels.

------------------------------------------------------------------------

## 3. Confirmed classification pipeline behaviour

The following details have been confirmed during the design discussion.

  Parameter                                 Confirmed behaviour
  ----------------------------------------- ----------------------------------------------
  Classification output                     All class scores are returned for each model
  Score type                                Independent confidence scores
  Original image                            Available separately
  Images per examination category           One image
  Result format                             JSON
  Independent vision-language model (VLM)   Not required

### 3.1 Score interpretation

The model scores are independent confidence scores, not a mutually
exclusive probability distribution.

For example, a model could return:

``` json
{
  "eczema": 82,
  "psoriasis": 67,
  "acne": 15
}
```

The engine must:

-   Preserve every class score received from the model.
-   Avoid assuming that all scores add up to 100%.
-   Avoid normalizing scores into a probability distribution.
-   Avoid interpreting a score directly as the probability that a
    patient has a disease.
-   Identify the highest-scoring classes while retaining the remaining
    results.
-   Use score definitions and validated model thresholds when these
    become available.

The exact meaning, calibration and validation characteristics of each
model's confidence score still need to be documented.

### 3.2 Image handling

-   The original examination image is available as a separate input.
-   There is one image per examination category.
-   The image should be attached to the relevant report section.
-   The current design does not include an independent VLM for
    re-examining the image.
-   Image interpretation will rely on the existing classification model
    outputs and their associated metadata.

The original image should be retained and linked to its examination
record. It should not be replaced by a generated or altered image in the
report.

------------------------------------------------------------------------

## 4. Proposed Clinical Intelligence Engine

The proposed system is a multi-component pipeline rather than a single
LLM prompt.

### 4.1 Proposed components

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  1\. Input Processing Engine         Receive and validate model JSON,
                                      original images, consultation
                                      summaries and patient identifiers.

  2\. Image Result Interpretation     Organize class labels and
                                      independent scores, identify
                                      leading outputs and preserve the
                                      complete result.

  3\. Patient History Retrieval       Retrieve relevant historical
                                      patient records.

  4\. Medical Knowledge Engine        Retrieve relevant medical knowledge
                                      and clinical guidelines.

  5\. Clinical Correlation Engine     Compare current observations,
                                      symptoms, history and relevant
                                      knowledge; identify agreement,
                                      uncertainty and missing
                                      information.

  6\. Report Generation Engine        Produce three audience-specific
                                      reports and attach relevant
                                      examination images.
  -----------------------------------------------------------------------

### 4.2 High-level data flow

``` text
Six Image Classification Models
              |
              v
       JSON Model Outputs
              |
              +--------------------+
              |                    |
              v                    v
       Original Images      Consultation Summary
              |                    |
              +---------+----------+
                        |
                        v
              Input Processing Engine
                        |
          +-------------+--------------+
          |                            |
          v                            v
  Image Result Processing       Patient History Retrieval
          |                            |
          +-------------+--------------+
                        |
                        v
              Medical Knowledge Engine
                        |
                        v
              Clinical Correlation Engine
                        |
                        v
                Safety / Validation
                        |
             +----------+----------+
             |          |          |
             v          v          v
          Doctor    Healthcare   Patient
          Report     Worker      Report
                     Report
             |          |          |
             +----------+----------+
                        |
                        v
             Attach Relevant Images
```

This is the proposed architecture. Component boundaries, execution order
and implementation choices will be finalized during the remaining design
discussion.

------------------------------------------------------------------------

## 5. Three report outputs

The system will generate three distinct summaries using the same
underlying examination and patient data. The language, level of detail
and intended use will differ.

### 5.1 Doctor report

The previously discussed doctor-report sections are:

1.  Symptoms and complaints.
2.  Image examination findings.
3.  Past medical history.
4.  Correlation of all findings.
5.  Possible clinical concerns.
6.  Missing or conflicting information.
7.  Referral urgency and follow-up.

The doctor report should retain relevant technical detail, source
information, uncertainty and distinctions between AI observations and
documented clinical facts.

### 5.2 Healthcare worker report

The worker-facing report should be practical and focused on examination
and care coordination. The working sections discussed so far include:

-   Complaints.
-   Examination observations.
-   Previous records.
-   Warning signs.
-   Next steps and referral.

The complete section structure remains to be finalized.

### 5.3 Patient report

The patient-facing report should use plain, understandable language. The
working content discussed so far includes:

-   Reported information.
-   Examination observations.
-   Simple explanation.
-   Follow-up instructions.

The complete section structure remains to be finalized. It should avoid
unnecessarily technical language and must not state an unconfirmed AI
classification as a diagnosis.

### 5.4 Shared report requirements

All three reports should:

-   Use the correct patient's data and examination.
-   Include relevant examination images.
-   Identify the examination category.
-   Preserve the model's class labels and scores where appropriate.
-   Distinguish patient-reported information, historical records,
    AI-generated observations and clinician-confirmed diagnoses.
-   Clearly identify missing, conflicting or unavailable information.
-   Avoid inventing findings, history, diagnoses, treatments or
    instructions.
-   Keep a traceable link to the source examination and image.

The reports should be generated independently for their respective
audiences, while remaining consistent with the same verified source
data.

------------------------------------------------------------------------

## 6. Patient History Intelligence and Retrieval

The historical retrieval approach selected in the earlier project
discussion is **Option D -- Hybrid Historical Retrieval**.

The patient database currently includes these six information
categories:

  Database category   Intended use
  ------------------- ----------------------------------------------------------
  Symptoms            Retrieve previous and ongoing complaints.
  Diagnosis           Retrieve documented previous and current diagnoses.
  Medications         Retrieve medication and treatment history.
  Reports             Retrieve previous examination and investigation reports.
  Allergies           Retrieve known allergies.
  Vitals              Retrieve historical measurements and trends.

### 6.1 Proposed retrieval sequence

1.  Identify the patient and current examination.
2.  Retrieve the latest previous examination.
3.  Retrieve historical symptoms relevant to the current examination.
4.  Retrieve documented diagnoses and their status.
5.  Retrieve current and previous medications.
6.  Retrieve relevant reports and investigation results.
7.  Retrieve known allergies.
8.  Retrieve relevant historical vitals.
9.  Organize the retrieved information chronologically.
10. Provide the relevant history to the clinical correlation and
    report-generation components.

### 6.2 Historical-data safeguards

-   Preserve dates and source references wherever available.
-   Distinguish active, resolved, discontinued and historical records
    when that status is available.
-   Do not automatically treat a historical diagnosis as a current
    diagnosis.
-   Do not assume a medication is currently being taken merely because
    it appears in an old record.
-   Identify missing dates or statuses rather than inventing them.
-   Avoid duplicating the same historical event in the report.
-   Retrieve information based on relevance as well as recency.

### 6.3 Pending database clarification

The database's date and status fields have not yet been confirmed.

The following question remains open:

**How is historical information stored?**

-   A. Every record has a date, timestamp and status (active/inactive).
-   B. Some records have dates and status.
-   C. Mostly plain text without structured dates/status.
-   D. Database structure is not finalized.

This must be confirmed before the retrieval implementation is finalized.

------------------------------------------------------------------------

## 7. Medical Knowledge Integration

The previous project discussion selected:

-   **Medical knowledge integration:** Option C.
-   **Retrieval deployment:** Both local and online.

The exact knowledge sources, guideline repositories, retrieval method,
source ranking, update policy and citation format still need to be
specified.

The medical knowledge component should support evidence-grounded
interpretation. It must not replace clinician judgment or convert a
model classification into a confirmed diagnosis.

------------------------------------------------------------------------

## 8. Development Hardware

### HP Victus -- Windows Laptop

The following system specifications were previously identified by the
user.

  Component              Specification
  ---------------------- --------------------------------------------------
  Laptop                 HP Victus
  Processor              Intel Core i5-12450H (2.00 GHz)
  RAM                    16 GB DDR4
  RAM speed              3200 MT/s
  GPU                    NVIDIA GeForce RTX 3050 Laptop GPU
  Dedicated GPU memory   4 GB VRAM
  Operating system       Windows 11
  RAM slots              2 of 2 occupied (based on a previous screenshot)

### 8.1 Hardware implications for development

This laptop will be the initial development and testing machine.

The available hardware should be considered when selecting local
language models, embedding models, image-processing workflows and
report-generation models.

In particular:

-   The 4 GB dedicated GPU memory is a significant constraint for larger
    local language models.
-   16 GB system RAM also limits how many large models and services can
    run simultaneously.
-   Model quantization, smaller models, CPU offloading and selective
    local/online execution may be necessary.
-   Existing image classifiers should be evaluated independently for
    their actual hardware requirements.
-   Performance should be measured using realistic patient records and
    complete report-generation workloads.

The final local-versus-online execution strategy will be decided after
model benchmarking.

------------------------------------------------------------------------

## 9. Current Design Decisions -- Summary

  -----------------------------------------------------------------------
  Area                    Current decision        Status
  ----------------------- ----------------------- -----------------------
  Number of image models  Six                     Confirmed

  Number of               60                      Confirmed
  classification labels                           

  Classification scores   All class scores        Confirmed

  Score interpretation    Independent confidence  Confirmed
                          scores                  

  Original images         Available               Confirmed

  Images per category     One                     Confirmed

  Result format           JSON                    Confirmed

  Independent VLM         Not required            Confirmed

  Report audiences        Doctor, healthcare      Confirmed
                          worker, patient         

  Historical retrieval    Option D -- Hybrid      Previously selected

  Patient database        Symptoms, diagnosis,    Confirmed
  categories              medications, reports,   
                          allergies, vitals       

  Medical knowledge       Option C                Previously selected
  integration                                     

  Retrieval deployment    Local and online        Previously selected

  Development laptop      HP Victus, i5-12450H,   Previously identified
                          16 GB RAM, RTX 3050 4   
                          GB                      
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 10. Remaining Design Requirements

The following items must be discussed and finalized before
implementation.

### Requirement 3 -- Patient history retrieval

-   Confirm the database record structure.
-   Confirm available timestamps and record statuses.
-   Decide how to retrieve relevant historical records.
-   Decide how to handle missing, conflicting and outdated information.
-   Define how current and historical findings should be compared.

### Requirement 4 -- Medical knowledge integration

-   Select medical knowledge sources.
-   Define local and online retrieval behaviour.
-   Decide how clinical guidelines are prioritized.
-   Define source citations and evidence traceability.
-   Define how conflicting medical information is handled.

### Requirement 5 -- Clinical correlation engine

-   Define how image classifications are correlated with symptoms.
-   Define how past diagnoses and medications affect interpretation.
-   Define how the system identifies contradictions and missing
    information.
-   Define clinical uncertainty and escalation rules.

### Requirement 6 -- Three report-generation engines

-   Finalize all sections for doctor, healthcare worker and patient
    reports.
-   Define the level of detail and language for each audience.
-   Define the generation prompts and structured output schemas.
-   Ensure consistency across the three reports.

### Requirement 7 -- Image attachment and report formatting

-   Define image storage and retrieval.
-   Define image-to-examination linking.
-   Decide report output formats.
-   Define image captions, class-score presentation and metadata.

### Requirement 8 -- Model selection and deployment

-   Select the reasoning and report-generation models.
-   Evaluate local models against online models.
-   Benchmark on the HP Victus.
-   Define privacy, security and patient-data handling.

### Requirement 9 -- Testing and validation

-   Test all six classification-model integrations.
-   Test historical-data retrieval.
-   Test clinical consistency and hallucination resistance.
-   Validate the three report formats.
-   Test missing, contradictory and low-confidence inputs.
-   Establish clinician review and approval workflows.

------------------------------------------------------------------------

## 11. Important Design Principles

The Clinical Intelligence Engine should follow these principles
throughout development:

1.  **Evidence first:** Every factual statement should be traceable to
    patient data, a model output or a medical knowledge source.
2.  **No invented information:** Missing information must remain missing
    or be explicitly marked as unavailable.
3.  **AI is not a diagnosis:** Classification outputs are observations
    for clinical review, not confirmed diagnoses.
4.  **Preserve raw outputs:** Never discard the original class scores or
    silently modify them.
5.  **Historical context matters:** Dates, record status and source must
    be considered.
6.  **Audience-specific reporting:** Doctor, healthcare worker and
    patient reports must use appropriate levels of detail.
7.  **Image traceability:** Every attached image must be linked to the
    correct patient and examination.
8.  **Safety and review:** Urgent concerns should be escalated according
    to validated clinical protocols, with appropriate human review.
9.  **Privacy:** Patient information must be handled with appropriate
    access controls, secure storage and data minimization.
10. **Validation before deployment:** Clinical use requires rigorous
    testing and qualified healthcare-professional oversight.

------------------------------------------------------------------------

## 12. Current Project Position

A first prototype of the pipeline exists and runs on made-up data. It is
**not** validated and must not be used with real patients. Sections 1-11
above are the design; sections 13-17 record what has actually been done.
Where the two differ, the code follows section 14.

## 13. Discussion and work log

| When | What happened | Result |
|---|---|---|
| Up to 17 Dec 2026 | Design discussion, as recorded in sections 1-11 | Inputs, report audiences and broad architecture settled |
| 18 Dec 2026 | Design notes reviewed | Gaps listed: tongue labels, image checking, age/pregnancy/current vitals, score type, overlapping wound models, raw scores in patient report |
| 18 Dec 2026 | Requirement added: explain findings with factors, supporting fact and publishing authority | Worded as "possible factors", because a classifier cannot establish a cause |
| 18 Dec 2026 | Prototype built | Case record, history lookup, four sourced topics, three reports |
| 18 Dec 2026 | Matching bug found and fixed | Family history or negated entries no longer count as the patient's condition |
| 18 Dec 2026 | Notes updated, run scripts added | This section, `run.py`, `add_history.py`, `case.json` |
| 18 Dec 2026 | Qwen3.5 4B chosen to try; model layer and architecture added | `llm.py`, section 19 |
| 18 Dec 2026 | One-click Windows setup added | `START.bat`, not yet tested on Windows |
| 18 Dec 2026 | First Windows run: self-test passed; login to the image database failed with HTTP 400 | Error message now shows Supabase's reason; test noise silenced |
| 18 Dec 2026 | Patient database connected (vitals + interview), interpretation rules and green/white pages added | `vitals.py`, `insight.py`, `reports.py`, section 21; tested only against a simulated server |
| 18 Dec 2026 | Supabase connection added: results and images read from `prediction_jobs` and the `medical-images` bucket | `supa.py`, `.env.example`, section 20; tested only against a simulated server |

## 14. Implementation status

| Item (requirement) | Status | Notes |
|---|---|---|
| Input validation | Done | Scores must be 0-100 |
| Score handling | Partly | All scores kept; only the top label per model is explained |
| History retrieval (3) | Partly | SQLite, date and optional status; returns all earlier records, no relevance ranking |
| Medical knowledge (4) | Partly | 4 topics in `knowledge.json`, local only, not clinician-approved |
| Clinical correlation (5) | Partly | Text matching of factors; no urgency levels |
| Three reports (6) | Partly | Draft HTML; sections need review |
| Images (7) | Partly | Downloaded from Supabase and embedded in reports; no quality or type check |
| Vitals and interview from the patient database | Partly | `vitals.py`; time-matched to the interview; not yet run against the real database |
| "What is happening" interpretation | Partly | `insight.py`: sourced rules for BP, temperature, SpO2, heart rate; no glucose, stress or ECG interpretation |
| Live model results | Partly | `supa.py`; not yet run against the real database |
| Local language model (8) | Partly | `llm.py` written; not yet run with a real model |
| Online retrieval (8) | Not started | |
| Security and privacy (8) | Not started | No login, no encryption |
| Testing and validation (9) | Started | 19 automated tests; no clinical validation |

Assumptions made: history records may lack date or status; the display
threshold of 50 is a placeholder, not a validated value.

Known limits: warning signs exist only for conjunctivitis. Severe or
proliferative retinopathy raises no urgent alert. A resolved diagnosis
still counts as "present" (its status is shown to the doctor). Sources
are US agencies.

## 15. What you need to do

- [ ] Run the demo on the HP Victus (section 17).
- [ ] **Change the Supabase password** (it was pasted into a chat) and **turn on row-level security** on the tables (the dashboard shows it disabled; see section 20).
- [ ] **Rotate the patient project's service key** (it was pasted into a chat). The system does not use it, only the public key.
- [ ] Make the patient tables readable for the public key (section 21), or tell us another way.
- [ ] Send a screenshot of the `bp_readings` table (the `bp` table has no timestamp column).
- [ ] Fill in `.env` with the email and password (see section 20).
- [ ] Tell us how a result is linked to a patient (see section 20) and send a screenshot of `prediction_results`.
- [ ] Install Ollama, try `--llm` and note speed and dropped summaries (section 19).
- [ ] Share one real JSON output from each of the six models.
- [ ] Check in each model's code whether scores are independent or sum to 100.
- [ ] Confirm how the real history database stores dates and status.
- [ ] Say what "Option C" (medical knowledge) refers to.
- [ ] Find a clinician to approve the knowledge text, thresholds, urgency rules and report sections.
- [ ] Choose the guideline sources to use where this will be deployed.

## 16. What is expected from the finished system

1. Accepts the six model outputs, images, consultation summary and history.
2. Explains each finding with possible factors, the supporting fact, the publishing authority and a link.
3. Produces consistent doctor, healthcare worker and patient reports.
4. Never presents an AI observation as a diagnosis or invents missing data.
5. Escalates urgent cases by clinician-approved rules.
6. Releases patient reports only after clinician approval (not yet enforced; reports are only marked DRAFT).

## 17. Guide: making it work

### Quick start (Windows)

1. Right-click `phcc_engine.zip` and choose **Extract All**.
2. Double-click `START.bat` in the new folder. If Windows shows a blue warning, choose **More info**, then **Run anyway**.
3. Press a key to confirm. It installs what is missing, runs the self-test, creates the reports and opens them.

The first run needs internet. Run the same file again any time.
`START.bat` has not yet been tested on a Windows machine.

### Manual steps

You need Python 3.9 or later. No extra packages.

1. Unzip `phcc_engine.zip` into a folder.
2. Open the folder in File Explorer, click the address bar, type `cmd`, press Enter.
3. Run `python --version`. If Windows cannot find it, try `py --version` and use `py` below.
4. Run `python demo.py`. Open the three files in the `output` folder.
5. Run `python test_engine.py`. It should end with `OK`.

**Your own test case** (use made-up data):

1. In `add_history.py`, edit the values, then run `python add_history.py`. Each run adds one record, so running it twice duplicates it.
2. Edit `case.json`. Use the same `patient_id`. Put the image next to it as `retina.jpg`.
3. Run `python run.py case.json`. Reports appear in `output\latest`.

**Input rules**

- Model names: `tongue`, `skin`, `burn_injury`, `wound`, `retina`, `external_eye`.
- Labels must match section 2 exactly. Scores are 0-100; multiply by 100 if your model gives 0-1.
- `consultation.factors` keys must be the lowercase terms in `knowledge.json` (for example `smoking`), with `true` or `false`.
- History categories: `symptom`, `diagnosis`, `medication`, `report`, `allergy`, `vital`. Dates are `YYYY-MM-DD`.

**Adding a condition:** copy an entry in `knowledge.json`, set its labels,
authority, link, date checked, fact and factor terms, then run the tests.

**Files:** `engine.py` (logic), `reports.py` (report layout),
`knowledge.json` (sources), `run.py` (your cases), `demo.py`,
`test_engine.py`, `llm.py` (section 19).

## 18. Keeping this file current

After each work session, add a row to section 13, update section 14 and
tick off section 15.


## 19. Architecture with the local Qwen model

```mermaid
flowchart TD
  A[Six image classifiers: JSON + images] --> C[engine.py: validate and score]
  B[Consultation summary] --> C
  H[(history.db)] --> C
  K[(knowledge.json: sourced facts)] --> C
  C --> R[Verified case record]
  R --> T[reports.py: fixed templates]
  R --> F[Numbered facts, no ID, dates or scores]
  F --> Q[Qwen3.5 4B in Ollama, this laptop only]
  Q --> G{Checks pass?}
  G -- yes --> T
  G -- no --> X[Summary left out]
  X --> T
  T --> D[Doctor draft]
  T --> W[Healthcare worker draft]
  T --> P[Patient draft]
  D & W & P --> V[Clinician review - not yet enforced]
```

**Division of work.** Code decides findings, factors, warnings and sources.
Qwen only writes a short summary from numbered facts. It adds a section and
never replaces the detailed one.

**Checks on each sentence:** cites a real fact; uses no new number; avoids
diagnosis and treatment wording; names no listed medical term absent from its
facts. One failure drops the whole summary. These checks cannot catch every
error, such as a reversed meaning, so clinician review is still required.

**Running it on the HP Victus**

1. Install Ollama for Windows from ollama.com.
2. Run `ollama pull qwen3.5:4b` (about 3.3 GB).
3. Run `python run.py case.json --llm`.
4. While it runs, `ollama ps` shows how much is on the GPU.

If it is too slow or runs out of memory, run `ollama pull qwen3.5:2b`, then
`set PHCC_MODEL=qwen3.5:2b` in the same command prompt and run again.
Run the image classifiers before the summary step, not at the same time.

**Status:** the code is tested with simulated model replies. It has not been
run against a real Qwen model.


## 20. Supabase connection

**What the dashboard tables are.** `prediction_jobs` holds one row per image
sent to a model: `input_label` (which model), `status` (pending, completed,
or failed), `image_path` (file in the `medical-images` bucket),
`predicted_class`, `confidence`, `result` (JSON with the scores),
`model_name` and timestamps. The `prediction_results` tab has not been seen yet.

**What `supa.py` does.**
1. Reads the login from `.env` (never from the code).
2. Signs in with the email and password, then reads the newest jobs.
3. Per model, takes the latest *completed* job from the last 48 hours
   (`--hours=N` changes this). Pending or failed jobs appear under
   "Missing information".
4. Reads scores from `result.probabilities`. If only `result.detected` exists
   (as for the tongue), each detected label gets the job's overall confidence
   and the report says so.
5. Downloads each image and embeds it in the reports. Doctor reports also show
   model name, job id and processing time.
6. Age is not recorded in the databases, so it shows as missing unless you add `--age=NN`. The consultation comes from the interview (section 21). History is still the local `history.db`.

**Setup.** `START.bat` opens Notepad with `.env` on first run. Fill in
`SUPABASE_USER_EMAIL` and `SUPABASE_USER_PASSWORD`. Keep the file private.

**Run by hand:** `python run.py case.json --supabase [--llm]`.

**Security.** Row-level security is off on the tables, so anyone holding the
project's public key may be able to read patient data. Turn it on and add
policies before real use. Rotate the password that was shared in chat.

**Open points.** The table has no patient column, so results are matched to a
patient by time window, or by `metadata.patient_id` if you start saving it.
Two people testing within 48 hours would be mixed up. Scores are assumed to
be percentages (0-100), as in the examples seen. Burn/injury and retina jobs
have not been seen yet.


## 21. Patient database, interview and interpretation

**Second Supabase project** (variables `VITALS_URL`, `VITALS_KEY` in `.env`; public key only, read only).

| Table | What the system uses | Time used for matching |
|---|---|---|
| `conversation_messages` | Latest interview (all turns), categories, suggested exams, emergency flag, patient id | `answered_at` |
| `Temperature` | temperature_c / temperature_f | `created_at` |
| `band_data` | spo2, stress, ecg | `created_at` |
| `bp` | sys, dia, hr | none: last row returned (order not guaranteed) |
| `glucose` | mg_dl / mmol_l | `datetime` (the reading's own date) |

**Matching.** The latest interview sets the examination time and the patient
id. For each vitals table the row closest in time is used if within 120
minutes (`--window=N`). Otherwise the latest row is shown but marked "not
current" and not interpreted. The vitals tables have no patient column, so
matching is by time only.

**What the system now says ("What is happening").** Fixed rules, each with its source:

| Measure | Rule | Source |
|---|---|---|
| Blood pressure | normal / elevated / stage 1 / stage 2 / severe categories | American Heart Association |
| Temperature | 38.0 C or higher = fever range; below 34 or above 42 C = device problem (project rule, no source) | US CDC |
| SpO2 | below 95 % = lower than usual | MedlinePlus (US NLM) |
| Heart rate | resting 60-100 bpm | American Heart Association |
| Stress, ECG, glucose | shown, not interpreted (units or context unknown) | none |

It also compares the interview with the images (for example "patient
reports an eye problem, image model says normal; examination still needed")
and lists suggested exams that have no result yet.

**Reports** are now green and white. Amber and red appear only for warnings.

**Reading the data.** The tables show "RLS policy" (row-level security on),
so the public key may be refused (HTTP 401/403); the run then reports "add a
read policy". `conversation_messages` has RLS disabled, which means anyone with
the public key can read and change it. Both need a deliberate decision before
real use. The system never uses the service key.

**Known gaps.** `bp` rows have no time, so BP statements say so. Interview
replies are speech-to-text (often garbled); the `choice_id` values (such as
`c_allergy`, `ew2`) are not decoded. An "allergy" category is treated as a
reported allergy factor. Age is missing. Thresholds assume adults.
Not built: an auto-refreshing live page.


## 22. Troubleshooting

| Message | Meaning | Fix |
|---|---|---|
| `Supabase answered 400 for /auth/v1/token` | The email or password in `.env` was rejected (or the email is not confirmed) | Open `.env`, fix `SUPABASE_USER_EMAIL` and `SUPABASE_USER_PASSWORD` (keep the single quotes), save, run `START.bat` again. If the password was changed, use the new one. Check the user exists under Authentication > Users in the image project. |
| `... answered 401 ...` | The key is not allowed to read that table | Add a read policy in Supabase (section 21) |
| `cannot reach Supabase` | No internet, or a wrong `SUPABASE_URL` | Check the connection and the URL in `.env` |
| `.env` file not found after saving | Notepad saved it as `.env.txt` | Rename it to `.env` (show file extensions in File Explorer) |

Warnings about "ResourceWarning" in older versions were harmless test noise.
