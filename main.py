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
ZRNG = SimRNG.InitializeRNSeed()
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
LoadingBays = SimClasses.Resource()
LoadingBaysQueue = SimClasses.FIFOQueue()
Forklifts = SimClasses.Resource()
ForkliftsQueue = SimClasses.FIFOQueue()