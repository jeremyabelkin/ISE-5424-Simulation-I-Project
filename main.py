# Main Python file

# PythonSim imports
import SimFunctions
import SimRNG
import SimClasses

# Python package imports
import math
import pandas
import numpy

## initialization and parameters
# initialize simulation
SimClasses.Clock = 0
ZRNG = SimRNG.InitializeRNSeed(1206)
Calendar = SimClasses.EventCalendar()

# rate parameters for arrival time (poisson)
arrival_rate = 1/18

# shape and rate parameters for service time (erlang)
forklift_service_shape = 4
forklift_service_rate = 1/40
driver_load_service_shape = 3
driver_load_service_rate = 1/12

# extra-credit: nonstationary Poisson process (NSPP) parameters
NPeriods = 9                                    # warehouse is open from 7 am - 4 pm (9 hours)
PeriodLength = 60                               # 60 minutes in an hour ("period")
ARate = [0.060555556, 0.107222222, 0.087777778, # ARate is arrival rate in trucks per minute
         0.045, 0.03, 0.049444444, 0.042777778,
         0.016666667, 0.006666667] 
MaxRate = max(ARate)                            # MaxRate is used for thinning in NSPP

# specify resources
numLoadingBays = 4
numForklifts = 2

# simulation replications
numReps = 10

# simulation statistics trackers
DailyWaitingParkingLotAvg = SimClasses.DTStat() # daily mean number of trucks waiting in parking lot
TimeParkingLotAvg = SimClasses.DTStat()         # mean time truck spends in parking ot
TimeWaitForkliftAvg = SimClasses.DTStat()       # mean time a truck waits for forklift after entering loading bay
LoadingBayBusyAvg = SimClasses.DTStat()         # utilization of bays
ForkliftBusyAvg = SimClasses.DTStat()           # utilization of forklifts
ParkingLot4pmAvg = SimClasses.DTStat()          # mean number of trucks still in parking lot at 4 pm

LoadingBays = SimClasses.Resource()             
LoadingBaysQueue = SimClasses.FIFOQueue()       # Trucks waiting in parking lot for loading bays
Forklifts = SimClasses.Resource()
ForkliftsQueue = SimClasses.FIFOQueue()

DailyWaitingParkingLotAvg = []
TimeParkingLotAvg = []
TimeWaitForkliftAvg = []
LoadingBayBusyAvg = []
ForkliftBusyAvg = []         
ParkingLot4pmAvg = []

# simulation functions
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