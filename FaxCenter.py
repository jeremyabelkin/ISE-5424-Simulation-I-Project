###############################################################

# Fax Center case study

# This code creates a discrete-event simulation of a 
# fax center with the following structure:
#   Entry Agents serve faxes on a FIFO basis.
#   20% of faxes go to a Specialist for more service
#       before being completed.
#   The remaining 80% are completed after service
#       from an Entry Agent.

# The service center is open from 8am to 4pm
#   and staffing can be changed at 12pm.

# Arrival rate is nonstationary Poisson but piecewise
#   constant per hour, given by 
#   4.37,6.24,5.29,2.97,2.03,2.79,2.36,1.04 faxes
#   per minute in 8am-9am, 9am-10am, ..., 3pm-4pm
#   respectively.

# Service rate at an entry agent is Normal(2.5, 1).
# Service rate at a specialist is Normal(4, 1).

# We desire 96% of simple faxes finishing in 10min
#   and 80% of "special" faxes (requiring a specialist)
#   finishing in 10min.

# Time units are in minutes.    

###############################################################

###############################################################
######################### IMPORTS #############################
###############################################################

# PythonSim imports
import SimFunctions 
import SimRNG 
import SimClasses

# Python package imports
import math
import pandas
import numpy

###############################################################
############## INITIALIZATION AND PARAMETERS ##################
###############################################################

# Initialize simulation 
ZRNG = SimRNG.InitializeRNSeed()
Calendar = SimClasses.EventCalendar()

# Mean and variance parameters for
#   normal distribution for service time
#   for regular and special faxes
RegMean = 2.5
RegVar = 1.0
SpMean = 4.0
SpVar = 1.0
RunLength = 480

# Center is open from 8am-4pm (8 hours)
# 60 minutes in an hour ("period")
# ARate is arrival rate in faxes per minute
# MaxRate is used for thinning in NSPP
NPeriods = 8
PeriodLength = 60
ARate = [4.37,6.24,5.29,2.97,2.03,2.79,2.36,1.04]
MaxRate = max(ARate)

# Specify staffing schedule
NumEntryAgentsAM = 15
NumEntryAgentsPM = 9
NumSpecialistsAM = 6
NumSpecialistsPM = 3

# Number of simulation replications
NumReps = 10

# Simulation statistics trackers
RegTIS = SimClasses.DTStat()
RegWithin10 = SimClasses.DTStat()
SpTIS = SimClasses.DTStat()
SpWithin10 = SimClasses.DTStat()
EntryAgents = SimClasses.Resource()
EntryAgentsQueue = SimClasses.FIFOQueue()
Specialists = SimClasses.Resource()
SpecialistsQueue = SimClasses.FIFOQueue()

# Example-specific statistics
# RegTISAvg: list of average time-in-system (min)
#   for regular faxes in each replication
# RegPropWithin10: list of proportion of 
#   regular faxes completed in <= 10min in each
#   replication
# SpTISAvg: same as RegTISAvg but for special faxes
# SpPropWithin10: same as RegPropWithin10 but
#   for special faxes
# EntryAgentsBusyAvg: list of average number of
#   busy EntryAgents units in each replication
# EntryAgentsQueueAvg: list of average queue length
#   for EntryAgents resource in each replication
# SpecialistsBusyAvg: same as EntryAgentsBusyAvg
#   but for Specialists 
# SpecialistsQueueAvg: same as EntryAgentsQueueAvg 
#   but for special faxes at the Specialists queue
# EndingTime: list of times at which all faxes
#   arriving before 4pm are completed
RegTISAvg = []
RegPropWithin10 = [] 
SpTimeAvg =[]
SpPropWithin10 = [] 
EntryAgentsBusyAvg = []
EntryAgentsQueueAvg = []
SpecialistsBusyAvg = [] 
SpecialistsQueueAvg = []
EndingTime = []

###############################################################
################## SIMULATION FUNCTIONS #######################
###############################################################

def NSPP(Stream):
    '''
    Generates next interarrival time from a nonstationary
        Poisson arrival process using thinning method
    Uses final hour's arrival rate for any possible arrivals
        that would occur after closing time 

    Input:
        Stream: integer, corresponding to random number stream

    Output: 
        nspp: float, positive, time until next nonstationary
            Poisson arrival 
    '''

    PossibleArrivalTime = SimClasses.Clock
    Ratio = 0

    while SimRNG.Uniform(0, 1, Stream) >= Ratio:
        PossibleArrivalTime += SimRNG.Expon(1.0/MaxRate, Stream)
        i = int(min(NPeriods,
            math.ceil(PossibleArrivalTime/PeriodLength)))
        Ratio = ARate[i-1]/MaxRate
    
    nspp = PossibleArrivalTime - SimClasses.Clock
    return nspp
    
def Arrival():
    '''
    Called when a new fax arrives
    
    If next arrival would occur after center has closed,
        function terminates and no next arrival is scheduled,
        otherwise, next arrival is scheduled
    If an Entry Agent is free, new fax seizes 1 unit and 
        starts service, otherwise fax is added to EntryAgentsQueue
    '''

    InterarrivalTime = NSPP(1)
    if SimClasses.Clock + InterarrivalTime > RunLength:
        return

    SimFunctions.Schedule(Calendar,"Arrival",InterarrivalTime)
    Fax = SimClasses.Entity()
    
    if EntryAgents.CurrentNumBusy < EntryAgents.NumberOfUnits:
        EntryAgents.Seize(1)
        SimFunctions.SchedulePlus(Calendar,
            "EntryAgentEndOfService",
            SimRNG.Normal(RegMean,RegVar,2),Fax)
    else:
        EntryAgentsQueue.Add(Fax)
               
def EntryAgentEndOfService(DepartingFax):
    '''
    Called when a fax finishes service at an Entry Agent

    Randomly sends 20% of faxes to Specialist
    If no Specialist needed, fax leaves and its
        time-in-system statistics are recorded

    If an Entry Agent is free and queue nonempty, start service
        on next fax, otherwise, free an Entry Agent
    '''
    
    if SimRNG.Uniform(0,1,3) < 0.2:
        SpecialArrival(DepartingFax)
    else:
        TIS = SimClasses.Clock - DepartingFax.CreateTime
        RegTIS.Record(TIS)
        RegWithin10.Record((TIS < 10))
    
    if (EntryAgentsQueue.NumQueue() > 0 and 
        EntryAgents.NumberOfUnits >= EntryAgents.CurrentNumBusy):
        NextFax = EntryAgentsQueue.Remove()
        SimFunctions.SchedulePlus(Calendar,
            "EntryAgentEndOfService",
            SimRNG.Normal(RegMean,RegVar,2),NextFax)
    else:
        EntryAgents.Free(1)

def SpecialArrival(SpecialFax):
    '''
    Called when a fax finishes service at an Entry Agent
        (specifically after EntryEntryAgentEndOfService function 
        is called) and requires service by a Specialist 

    If a Specialist is free, the fax seizes 1 unit
        and starts service, otherwise, the fax is added to
        SpecialistsQueue
    '''

    if Specialists.CurrentNumBusy < Specialists.NumberOfUnits:
        Specialists.Seize(1)
        SimFunctions.SchedulePlus(Calendar,
            "SpecialistEndOfService",
            SimRNG.Normal(SpMean,SpVar,4),SpecialFax)
    else:
        SpecialistsQueue.Add(SpecialFax)

def SpecialistEndOfService(DepartingFax):
    '''
    Called when a fax finishes service at a Specialist

    Fax leaves and its time-in-system statistics are recorded
    If a Specialist is free and queue nonempty, start service 
        on next fax, otherwise, free a Specialist
    '''

    TIS = SimClasses.Clock - DepartingFax.CreateTime
    SpTIS.Record(TIS)
    SpWithin10.Record((TIS < 10))
    
    if (SpecialistsQueue.NumQueue() > 0 and 
        Specialists.NumberOfUnits >= Specialists.CurrentNumBusy):
        NextFax = SpecialistsQueue.Remove()
        SimFunctions.SchedulePlus(Calendar,
            "SpecialistEndOfService",
            SimRNG.Normal(SpMean,SpVar,4),NextFax)
    else:
        Specialists.Free(1)

def ChangeStaff():
    '''
    Called at "ChangeStaff" event at noon

    Updates units for EntryAgents and Specialists
    If the number of EntryAgents increases after
        staff change, new EntryAgents begin
        service on faxes in EntryAgentsQueue,
        if any
    Similarly for Specialists    
    '''

    EntryAgents.SetUnits(NumEntryAgentsPM)
    Specialists.SetUnits(NumSpecialistsPM)

    while (EntryAgentsQueue.NumQueue() > 0 
        and (EntryAgents.NumberOfUnits 
            >= EntryAgents.CurrentNumBusy)):

        NextFax = EntryAgentsQueue.Remove()
        EntryAgents.Seize(1)

        SimFunctions.SchedulePlus(Calendar,
            "EntryAgentEndOfService",
            SimRNG.Normal(RegMean,RegVar,2),NextFax)

    while (SpecialistsQueue.NumQueue() > 0
        and (Specialists.NumberOfUnits 
        >= Specialists.CurrentNumBusy)):

        NextFax = SpecialistsQueue.Remove()
        Specialists.Seize(1)
        
        SimFunctions.SchedulePlus(Calendar,
            "SpecialistEndOfService",
            SimRNG.Normal(SpMean,SpVar,4),NextFax)

###############################################################
################# RUN SIMULATION EXPERIMENT ###################
###############################################################

for reps in range(NumReps):

    # Initialization
    # Reset number of EntryAgents and specialists to AM staffing
    # Schedule first arrival and ChangeStaff event at noon
    SimFunctions.SimFunctionsInit(Calendar)
    EntryAgents.SetUnits(NumEntryAgentsAM)
    Specialists.SetUnits(NumSpecialistsAM)
    SimFunctions.Schedule(Calendar, "Arrival", NSPP(1))
    SimFunctions.Schedule(Calendar, "ChangeStaff", 
        (NPeriods/2)*PeriodLength)
    
    # Main simulation loop
    while Calendar.N() > 0:
        NextEvent = Calendar.Remove()
        SimClasses.Clock = NextEvent.EventTime

        if NextEvent.EventType == "Arrival":
            Arrival()
        elif NextEvent.EventType == "EntryAgentEndOfService":
            EntryAgentEndOfService(NextEvent.WhichObject)
        elif NextEvent.EventType == "SpecialistEndOfService":
            SpecialistEndOfService(NextEvent.WhichObject)
        elif NextEvent.EventType == "ChangeStaff":
            ChangeStaff()

    # At end of replication, store stats in lists
    RegTISAvg.append(RegTIS.Mean())
    EntryAgentsQueueAvg.append(EntryAgentsQueue.Mean())
    RegPropWithin10.append(RegWithin10.Mean()) 
    
    SpTimeAvg.append(SpTIS.Mean())
    SpecialistsQueueAvg.append(SpecialistsQueue.Mean())
    SpPropWithin10.append(SpWithin10.Mean())
    
    EntryAgentsBusyAvg.append(EntryAgents.Mean())
    SpecialistsBusyAvg.append(Specialists.Mean())
    EndingTime.append(SimClasses.Clock)

###############################################################
################### SIMULATION OUTPUT #########################
###############################################################

output = pandas.DataFrame(
    {"RegTISAvg": RegTISAvg, 
    "EntryAgentsQueueAvg": EntryAgentsQueueAvg, 
    "EntryAgentsBusyAvg":EntryAgentsBusyAvg, 
    "SpTimeAvg": SpTimeAvg, 
    "SpecialistsQueueAvg": SpecialistsQueueAvg, 
    "SpecialistsBusyAvg": SpecialistsBusyAvg, 
    "RegPropWithin10": RegPropWithin10, 
    "SpPropWithin10": SpPropWithin10, 
    "EndingTime": EndingTime})
output.to_csv("output.csv", sep=",")

print("Means") 
print(output.mean())

print("95% CI Half-Width")
print(1.96*numpy.sqrt(output.var()/len(output)))