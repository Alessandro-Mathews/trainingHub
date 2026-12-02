cmake_minimum_required(VERSION 3.20)

project(TrainingHub
    VERSION 0.1.0
    LANGUAGES CXX
)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(Drogon CONFIG REQUIRED)
find_package(unofficial-argon2 CONFIG REQUIRED)

add_executable(traininghub
    src/main.cpp
    src/database/SqliteConfig.cpp

    src/controllers/HealthController.cpp
    src/controllers/AcademiaController.cpp
    src/controllers/PerfilController.cpp
    src/controllers/AuthController.cpp
    src/controllers/UsuarioController.cpp
    src/controllers/AlunoController.cpp
    src/controllers/InstrutorController.cpp
    src/controllers/PlanoController.cpp
    src/controllers/ExercicioController.cpp
    src/controllers/TreinoController.cpp
    src/controllers/TreinoExercicioController.cpp
    src/controllers/AlunoTreinoController.cpp
    src/controllers/RestricaoAlunoController.cpp
    src/controllers/MatriculaController.cpp
    src/controllers/RecomendacaoController.cpp

    src/repositories/AcademiaRepository.cpp
    src/repositories/PerfilRepository.cpp
    src/repositories/UsuarioRepository.cpp
    src/repositories/AuthContextRepository.cpp
    src/repositories/AlunoRepository.cpp
    src/repositories/InstrutorRepository.cpp
    src/repositories/PlanoRepository.cpp
    src/repositories/ExercicioRepository.cpp
    src/repositories/TreinoRepository.cpp
    src/repositories/TreinoExercicioRepository.cpp
    src/repositories/AlunoTreinoRepository.cpp
    src/repositories/MatriculaRepository.cpp
    src/repositories/RestricaoAlunoRepository.cpp
    src/repositories/RecomendacaoRepository.cpp

    src/services/AcademiaService.cpp
    src/services/PerfilService.cpp
    src/services/AuthService.cpp
    src/services/UsuarioService.cpp
    src/services/AlunoService.cpp
    src/services/InstrutorService.cpp
    src/services/PlanoService.cpp
    src/services/ExercicioService.cpp
    src/services/TreinoService.cpp
    src/services/TreinoExercicioService.cpp
    src/services/AlunoTreinoService.cpp
    src/services/MatriculaService.cpp
    src/services/RestricaoAlunoService.cpp
    src/services/RecomendacaoService.cpp

    src/security/SessionManager.cpp
    src/security/PasswordHasher.cpp
    src/security/AuthenticationFilter.cpp
    src/security/AuthorizationService.cpp
    src/security/AuthorizationGuard.cpp

    src/optimization/RecomendacaoModelo.cpp
    src/optimization/FiltroExercicios.cpp
    src/optimization/CombinacoesGrupos.cpp
    src/optimization/DistribuicaoDias.cpp
    src/optimization/PontuacaoRecomendacao.cpp
    src/optimization/MotorRecomendacao.cpp
)

target_include_directories(traininghub
    PRIVATE
        ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_link_libraries(traininghub
    PRIVATE
        Drogon::Drogon
        unofficial::argon2::libargon2
        SQLite3_lib
)
