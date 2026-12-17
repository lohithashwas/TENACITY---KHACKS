import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spokenNumber,parseVoiceAnswer,flowCommand,questionPrompt} from '../app/voice-flow.mjs';
import {voiceText} from '../app/voice-translations.mjs';
import {speechChunks} from '../app/speech-engine.mjs';
const source=readFileSync(new URL('../app/components.jsx',import.meta.url),'utf8');
const checks=Function('return '+source.match(/export const checks = (\[[\s\S]*?\n\]);/)[1])();
for(const check of checks) for(const question of check.questions) for(const language of ['en','ta','hi']){
  assert.ok(questionPrompt(question,language));
  if(language!=='en') assert.notEqual(voiceText(question.label,language),question.label,question.label+' missing '+language);
  question.options?.forEach((option,index)=>{
    assert.equal(parseVoiceAnswer(question,String(index+1),language),option);
    assert.equal(parseVoiceAnswer(question,voiceText(option,language),language),option);
    if(language!=='en')assert.notEqual(voiceText(option,language),option,option+' missing '+language);
  });
  if(question.options)assert.equal(parseVoiceAnswer(question,'something else',language),null);
}
for(const [text,expected] of [['forty two',42],['twenty four point five',24.5],['௪௨',42],['४२',42],['ஏழு',7],['तीन',3],['one hundred and twenty',120]])assert.equal(spokenNumber(text),expected,text);
assert.equal(parseVoiceAnswer({type:'number',key:'age'},'42 or 43'),null);
assert.equal(parseVoiceAnswer({type:'number',key:'activity'},'eight'),null);
assert.equal(parseVoiceAnswer({type:'number',key:'age'},'2.5'),null);
assert.equal(parseVoiceAnswer({key:'reading'},'120 over 80'),'120/80');
assert.equal(parseVoiceAnswer({key:'reading'},'80 over 120'),null);
assert.equal(parseVoiceAnswer({type:'date'},'2026-02-31'),null);
assert.equal(parseVoiceAnswer({options:['No','Yes']},'not yes'), null);
for(const command of ['repeat','மீண்டும்','दोहराओ'])assert.equal(flowCommand(command),'repeat');
assert.ok(speechChunks('word '.repeat(500)).every(chunk=>chunk.length<190));
console.log('PASS: all 10 checks, every option in English/Tamil/Hindi, numbers, range checks, commands and chunking.');
