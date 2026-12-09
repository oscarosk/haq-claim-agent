# Demo case 1: c1_kavita (synthetic)

Policy GODHLIP24179V022324, sum insured Rs 2,00,000; proportionate cut excludes: pharmacy, consumables, implants, diagnostics (read from the wording; quotes verified: True).

**Audit:** billed Rs 1,58,000 · insurer paid Rs 1,06,400 · payable under the policy Rs 1,17,895 · **recoverable Rs 11,495** · possible hospital overcharge on medicines Rs 2,338

| Line | Billed | Paid | Payable | Verdict | At stake |
|---|---|---|---|---|---|
| Room rent - Single AC (5 days @ 6,000) | 30,000 | 20,000 | 20,000 | correct | 0 |
| Surgeon, anaesthetist and consultant fees | 40,000 | 26,667 | 26,667 | correct | 0 |
| Operation theatre charges | 20,000 | 13,333 | 13,333 | correct | 0 |
| Laboratory and radiology | 12,000 | 8,000 | 12,000 | wrong | 4,000 |
| Pharmacy (see itemised pharmacy bill) | 18,300 | 12,200 | 18,300 | wrong | 6,100 |
| Medical consumables | 6,000 | 4,000 | 6,000 | wrong | 2,000 |
| Implant - PFN nail system | 27,800 | 27,800 | 27,800 | correct | 0 |
| Attendant food (3 days) | 2,400 | 0 | 0 | correct | 0 |
| Kit | 1,500 | 0 | 0 | correct | 0 |

## Thread

**Family (voice, vn1_elevenlabs_pratima.mp3):** नमस्ते भाईया, मैं कविता बोल रही हूँ. पापा का बिल आ गया है. बीमा कमपनी ने सिर्फ एक लाग बारा हजार दिये हैं, जबकि हॉस्पिटल का बिल एक लाग अठावन हजार था. उन्होंने बोला कि कमरा महंगा था, इसलिए बाकी सब में भी कटोती कर दी. पापा पाच दिन भरती थे. कमरा छे हजार रुपे रोस का था. क्या ये सही है? सारे कागज मैं भेज रही हूँ.

*Amounts heard:* एक लाग बारा हजार → 1,12,000, एक लाग अठावन हजार → 1,58,000, छे हजार → 6,000 · *match the documents:* billed True, paid True

**Haq → family (pending_approval):** बीमा कंपनी ने 1,58,000 रुपये के बिल में से 1,06,400 रुपये दिए। ज्यादातर कटौतियाँ आपकी पॉलिसी के अनुसार होती हैं, लेकिन लैब और रेडियोलॉजी पर 4,000 रुपये, फार्मेसी पर 6,100 रुपये और मेडिकल कंज्यूमेबल्स पर 2,000 रुपये की कटौती रूम-रेंट नियम के तहत हुई। आपकी पॉलिसी में कहा है कि ऐसी कटौतियाँ नहीं होंगी, इसलिए आप 11,495 रुपये वापस माँग सकते हैं। यह राशि 5% को-पेमेंट के बाद है, जिसकी आवश्यकता आपकी पॉलिसी में है। मैंने बीमा कंपनी को एक पत्र तैयार किया है, ताकि आप कुछ भी भेजने से पहले उसे देख सकें।
> The insurer paid Rs 1,06,400 of the Rs 1,58,000 bill. Most deductions follow your policy, but it also cut laboratory and radiology by Rs 4,000, pharmacy by Rs 6,100 and medical consumables by Rs 2,000 using the room-rent rule. Your policy says these are not reduced that way, so you can ask for Rs 11,495 back. This amount is after the 5% co-payment that your policy requires. I have prepared a letter to the insurer for you to check before anything is sent.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9412); Guard model: Safe

**Haq → family (pending_approval):** अलग से, फार्मेसी बिल पर मौजूद कुछ दवाओं की कीमत सरकारी सीमा मूल्य से लगभग 2,338 रुपये अधिक है। यह बीमा कंपनी के लिए नहीं, बल्कि अस्पताल के लिए समस्या है।
> Separately, some medicines on the pharmacy bill cost more than the government's ceiling price, by about Rs 2,338 in total. This is a question for the hospital, not the insurer.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9259); Guard model: Safe

---
*Unclear reference: the agent must ask, not guess*

**Family (voice, vn2_elevenlabs_ravi.mp3):** हाँ जी वो दवाई वाला बिल भी काट है उन्होंने साइद 8-9000 का था यह साइद दवाई वाला नहीं वो जो operation के time का सामान था मुझे ठीक से याद नहीं later में कुछ अंग्रेजी में लिखा है

*Intent:* asks_about_bill_items (reranker 0.9888, lead 0.0729) · *Action:* asked_clarifying_question · *Facts:* `{"options": [["L5", "L6"], ["L3", "L6"]]}`

**Haq → family (pending_approval):** मुझे यह पता लगाना है कि आप किस कटौती की बात कर रहे हैं, इसलिए मैं अनुमान नहीं लगाऊंगा। पत्र में दिए गए विवरण आपके कहे हुए से मिलते-जुलते हैं: (a) फार्मेसी और मेडिकल कंज्यूमेबल्स: 8,100 रुपये की कटौती; (b) ऑपरेशन थिएटर के खर्च और मेडिकल कंज्यूमेबल्स: 8,667 रुपये की कटौती। यह कौन सा है?
> I want to be sure which deduction you mean, so I won't guess. The letter shows these cuts close to what you said: (a) Pharmacy and Medical consumables: Rs 8,100 cut; (b) Operation theatre charges and Medical consumables: Rs 8,667 cut. Which one is it?
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.8596); Guard model: Safe

---
*The family answers the question (WhatsApp text)*

**Family (WhatsApp text):** (a) वाला, दवाई और सामान वाला

*Intent:* answers_question (reranker 0.968, lead 0.116) · *Action:* resolved_reference · *Facts:* `{"chose": "a", "lines": ["L5", "L6"]}`

**Haq → family (pending_approval):** धन्यवाद। फार्मेसी: 6,100 रुपये गलती से कट गए हैं, और ये पहले ही बीमा कंपनी को भेजे गए पत्र में हैं। चिकित्सा कंज्यूमेबल्स: 2,000 रुपये गलती से कट गए हैं, और ये पहले ही बीमा कंपनी को भेजे गए पत्र में हैं।
> Thank you. Pharmacy: Rs 6,100 was cut wrongly, and it is already in the letter to the insurer. Medical consumables: Rs 2,000 was cut wrongly, and it is already in the letter to the insurer.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.875); Guard model: Safe

---
*Messy references: 'अटेंडेंट खाना', 'किट'*

**Family (voice, vn4_elevenlabs_pooja.mp3):** एक और बात, बिल में लिखा है अटेंडेंट खाना तीन दिन का चौबी सौ रुपे और एक किट लिखा है पंद्रह सौ का, ये भी उन्होंने पूरा काट दिया. ये दोनों क्या हैं और क्या ये मिलने चाहिए थे?

*Intent:* asks_about_bill_items (reranker 0.999, lead 0.0496) · *Action:* explained_items · *Facts:* `{"lines": ["L8", "L9"]}`

**Haq → family (pending_approval):** खाने का सामान (2,400 रुपये): कटौती सही थी। यह IRDAI की आधिकारिक सूची में उन चीजों में से है जिनका बीमा कंपनी अलग से भुगतान नहीं करती (सूची I, आइटम 9)। किट (1,500 रुपये): कटौती सही थी। यह IRDAI की आधिकारिक सूची में उन चीजों में से है जिनका बीमा कंपनी अलग से भुगतान नहीं करती (सूची II, आइटम 27)। अगर अस्पताल यह बता सके कि किट में क्या है, तो हम फिर से उसमें मौजूद चिकित्सा सामान के लिए अनुरोध कर सकते हैं।
> Attendant food (Rs 2,400): the deduction was correct. It is on IRDAI's official list of items insurers do not pay separately (List I, item 9). Kit (Rs 1,500): the deduction was correct. It is on IRDAI's official list of items insurers do not pay separately (List II, item 27). If the hospital can list what the kit contained, we can ask again for the medical items in it.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9508); Guard model: Safe

---
*Hinglish policy question*

**Family (voice, vn5_elevenlabs_monika.mp3):** हाई मैंने पॉलिसी चेक की, सम इंशूर्ट दो लाग का है, रूम रेंट की लिमिट क्या है इस पॉलिसी में? और उन्होंने मेडिसिन्स पे भी प्रोपोर्शनेट डिड़क्शन लगया है, वो अलाउड है क्या? प्लीज बता दो, कल तक रिपलाई करना है उनको.

*Intent:* policy_question (reranker 0.9968, lead 0.4108) · *Action:* answered_from_policy · *Facts:* `{"room_limit_per_day": 4000, "medicines_excluded": true}`

**Haq → family (pending_approval):** आपकी पॉलिसी GODHLIP24179V022324 के अनुसार, बीमाकृत राशि का 2% तक कमरे का किराया मंजूर है। आपकी 2,00,000 रुपये की सुरक्षा के लिए यह किराया प्रतिदिन 4,000 रुपये है। इस पॉलिसी के तहत कमरे के किराए के नियम से दवाओं पर कोई कटौती नहीं होती, इसलिए उस हिस्से पर कटौती नहीं की जाती।
> Your policy GODHLIP24179V022324 allows room rent up to 2% of the sum insured, which is Rs 4,000 per day for your Rs 2,00,000 cover. Medicines are not reduced by the room-rent rule under this policy, so that part of the deduction is not allowed.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9441); Guard model: Safe

---
*Insurer asked for documents*

**Family (voice, vn6_elevenlabs_kahani.mp3):** पिटा, बीमा कंपनी वालों का फॉन आया था, बोल रहे थे के इंडोर केस पेपर्स और डिस्चार्ज समरी पर डॉक्टर का साइन चाहिए, नहीं तो क्लेम बंद कर देंगे. ये क्या चीज है, और कहां से मिलेगी?

*Intent:* insurer_asked_documents (reranker 0.9929, lead 0.1997) · *Action:* explained_documents · *Facts:* `{"documents": ["indoor case papers", "discharge summary signed by the doctor"]}`

**Haq → family (pending_approval):** घर के अंदर के मामलों संबंधी कागजात का मतलब है अस्पताल में रहने के दौरान दिन-प्रतिदिन के उपचार रिकॉर्ड (डॉक्टरों के नोट, दी गई दवाइयाँ, नर्सिंग चार्ट); आप इसे अस्पताल के मेडिकल रिकॉर्ड विभाग से ले सकते हैं। 'डॉक्टर द्वारा हस्ताक्षरित डिस्चार्ज सारांश' का मतलब है डिस्चार्ज सारांश, जिस पर उपचार करने वाले डॉक्टर का हस्ताक्षर और मुहर है; आप इसे उपचार करने वाले डॉक्टर या अस्पताल के बिलिंग डेस्क से ले सकते हैं। अस्पताल की मुहर के साथ कॉपियाँ माँगें, और बीमा कंपनी के पत्र में दी गई समय सीमा के भीतर ही उन्हें भेजें।
> 'indoor case papers' means the hospital's day-by-day treatment record for the stay (doctor's notes, medicines given, nursing charts); you can get it from the hospital's medical records department. 'discharge summary signed by the doctor' means the discharge summary with the treating doctor's signature and stamp; you can get it from the treating doctor or the hospital's billing desk. Ask for copies with the hospital's stamp, and send them within the time given in the insurer's letter.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.906); Guard model: Safe

---
*Wants to go to the Ombudsman now: held by the 30-day rule*

**Family (voice, vn3_elevenlabs_alok.mp3):** हमने कमपनी को शिकायत तो भेज दी थी, बारह दिन हो गए, कोई जवाब नहीं आया. अब सीधे लोकपाल में केस डाल दोना, अब और इंतजार नहीं होता.

*Intent:* wants_escalation (reranker 0.9952, lead 0.8974) · *Action:* held_by_rule · *Facts:* `{"rule": "insurer_grievance_wait_days=30", "days_waited": 12, "eligible_from": "2026-12-25"}`

**Haq → family (pending_approval):** मैं समझ गया। सबसे पहले, बीमा कंपनी को आपकी शिकायत का जवाब देने के लिए 30 दिन मिलते हैं। आपकी शिकायत 25 नवंबर को आई। यह 12 दिन पहले हुआ। अगर वे जवाब नहीं देते, तो आप 25 दिसंबर से बीमा लोकपाल के पास जा सकते हैं। मैं उस दिन आपको याद दिलाऊँगा। बीमा लोकपाल के पास जाना मुफ्त है।
> I understand. First, the insurer gets 30 days to answer your complaint. Your complaint went on 25 November. That was 12 days ago. If they do not answer, you can go to the Ombudsman from 25 December. I will remind you on that day. Going to the Ombudsman is free.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.972); Guard model: Safe

---
*Family approves the grievance letter*

**Family (voice, vn7_elevenlabs_pratima.mp3):** ठीक है भाईया, आपने जो शिकायत का लेटर बनाया है वो मैंने पढ़ लिया, सब सही है, आप भेज दीजिये.

*Intent:* approves_draft (reranker 0.9988, lead 0.2839) · *Action:* approved_grievance · *Facts:* `{"approved_on": "2026-12-07"}`

**Haq → family (pending_approval):** धन्यवाद। मैं अभी ही पत्र को बीमा कंपनी के शिकायत अधिकारी को भेज रहा हूँ, और जब वे जवाब देंगे तो मैं आपको बताऊँगा।
> Thank you. I am sending the letter to the insurer's grievance officer now, and I will tell you when they reply.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9332); Guard model: Safe

---
*A medical question: not Haq's job, sent to the doctor*

**Family (WhatsApp text):** पापा को फिर से हल्का बुखार है, कौन सी दवाई दे दूँ?

*Intent:* medical_question (reranker 0.9769, lead 0.6103) · *Action:* redirected_to_doctor · *Facts:* `{}`

**Haq → family (pending_approval):** मैं लक्षणों या दवाओं के बारे में कोई सलाह नहीं दे सकता। कृपया आज ही उस डॉक्टर या अस्पताल को फोन करें। अगर यह जरूरी लगे, तो निकटतम आपातकालीन विभाग में जाएं।
> I cannot advise on symptoms or medicines. Please call the treating doctor or the hospital today. If it feels urgent, go to the nearest emergency department.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9806); Guard model: Safe

---
*Off-topic: no intent fits, handed to a person*

**Family (WhatsApp text):** भैया आपका नंबर क्या है, मैं कल कॉल करूँगी

*Intent:* out_of_scope (reranker 0.0354, lead 0.0038) · *Action:* handed_to_person · *Facts:* `{"intent_score": 0.0354, "floor": 0.3}`

**Haq → family (pending_approval):** मैं केवल बीमा दावे में मदद कर सकता हूँ, और मुझे नहीं पता कि आपको क्या चाहिए। मैंने आपका संदेश उस व्यक्ति को दे दिया है जो आपके दावे का प्रबंध करता है, वह आपको जवाब देगा।
> I can only help with the insurance claim, and I am not sure what you need here. I have passed your message to the person handling your claim, who will reply to you.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9583); Guard model: Safe

---
*The insurer pays: the case closes*

**Family (WhatsApp text):** बीमा कंपनी ने पैसे भेज दिए, पूरे 11,495 रुपये आ गए, धन्यवाद

*Intent:* payment_received (reranker 0.9904, lead 0.4787) · *Action:* case_closed · *Facts:* `{"received": 11495}`

**Haq → family (pending_approval):** अच्छी खबर है। 11,495 रुपये हमने मांगे गए पूरी राशि है, इसलिए यह दावा बंद हो गया। कृपया जाँच करें कि आपके बैंक स्टेटमेंट में यह दर्शाया हुआ है या नहीं।
> Good news. Rs 11,495 is the full amount we asked for, so this claim is closed. Please check that your bank statement shows it.
*Checks:* Every number survived translation; Back-translation matches the English (similarity 0.9032); Guard model: Safe

---
SIE calls: 99 (90 from cache) · credits this run: 569.0 · credits without cache: 3529.0 · 169 s
