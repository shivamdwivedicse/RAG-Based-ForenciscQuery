FICTIONAL DATA FOR HACKATHON DEMO

# RAG demo questions

## Answerable

1. **What are the three missing prototype inventory IDs?**  
   Expected answer: NX-P1-041, NX-P1-042, and NX-P1-043.  
   Source: `data/police_report.txt`

2. **Where and when were the laptops reported stolen?**  
   Expected answer: Nexora Labs, 18 Kalpana Circuit, Sarayu Nagar, Lucknow; incident window approximately 10:45 PM–11:20 PM IST on 14 March 2026.  
   Source: `data/police_report.txt`

3. **What time did guard Ramesh Yadav say he heard a sound and saw a person?**  
   Expected answer: He heard a metallic sound at about 10:52 PM and saw a person around 10:56 PM.  
   Source: `data/witness_statement_1.txt`

4. **What time did cleaner Sunita Devi place the corridor crossing, and how does it differ from the guard's account?**  
   Expected answer: About 10:49 PM, earlier than the guard's reported sighting around 10:56 PM.  
   Source: `data/witness_statement_2.txt`

5. **What happened on camera CAM-SVC-03 at 10:52 PM?**  
   Expected answer: The service-door sensor changed to open; the image did not show a clear face.  
   Source: `data/cctv_log.csv`

6. **What was notable about the 11:04 PM login for rahul_k?**  
   Expected answer: It was marked `suspicious_success` from device NXL-RK-04 at the Nexora Labs office, using IP 198.51.100.34.  
   Source: `data/login_log.csv`

7. **What workplace disagreement appears in the chat excerpt?**  
   Expected answer: Rahul K. objected to how prototype work was credited and raised a pending test-profile access request.  
   Source: `data/chat_messages.txt`

8. **Did the preliminary fingerprint examination identify a person?**  
   Expected answer: No. The impressions were incomplete and there were no authorized reference prints for comparison, so no identification or exclusion was possible.  
   Source: `data/forensic_lab_report.txt`

## Unanswerable from these documents

1. **What is the registration number of the transport used to leave the scene?**  
   Expected answer: The documents do not provide this information.

2. **Where are the three prototype laptops now?**  
   Expected answer: The documents do not establish their current location.

3. **Who physically used the rahul_k account at 11:04 PM?**  
   Expected answer: The login record shows account activity but does not identify the person using it.

4. **What was the exact retail serial number of each missing laptop?**  
   Expected answer: No retail serial numbers are recorded in the initial complaint.
