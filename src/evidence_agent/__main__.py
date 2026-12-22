from . import EvidenceAgent, EvidenceRecord
def main():
    recs=[EvidenceRecord("E1","Fictional harbor report","The fictional harbor counted 42 boats in June.")]
    print(EvidenceAgent(recs).answer("How many boats did the fictional harbor count in June?"))
if __name__=="__main__": main()
